"""HTTP & Playwright authentication, CSRF parsing, and opaque-box Admin form helpers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import requests
import urllib3
from lxml import html as lxml_html
from playwright.sync_api import Page

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def extract_antiforgery_token(html_text: str) -> str:
    """Extract ASP.NET Core ``__RequestVerificationToken`` from HTML."""
    if html_text:
        try:
            doc = lxml_html.fromstring(html_text)
            tokens = doc.xpath("//input[@name='__RequestVerificationToken']/@value")
            if tokens and tokens[0]:
                return str(tokens[0])
        except Exception:  # noqa: BLE001
            pass

        match = re.search(
            r'name=["\']__RequestVerificationToken["\'][^>]*value=["\']([^"\']+)["\']',
            html_text,
            flags=re.IGNORECASE,
        )
        if not match:
            match = re.search(
                r'value=["\']([^"\']+)["\'][^>]*name=["\']__RequestVerificationToken["\']',
                html_text,
                flags=re.IGNORECASE,
            )
        if match:
            return match.group(1)

    raise AssertionError("Expected __RequestVerificationToken hidden input in HTML form")


def is_login_redirect(resp: requests.Response) -> bool:
    """True when response redirects to /Account/Login."""
    if resp.status_code not in (301, 302, 303, 307, 308):
        return False
    loc = resp.headers.get("Location", "").lower()
    return "/account/login" in loc


def is_https_upgrade_redirect(resp: requests.Response) -> bool:
    """True when response is an HTTP->HTTPS scheme redirect (not an auth redirect)."""
    if resp.status_code not in (301, 302, 303, 307, 308):
        return False
    loc = resp.headers.get("Location", "")
    return loc.lower().startswith("https://") and "/account/login" not in loc.lower()


def is_auth_rejected_or_redirected(resp: requests.Response) -> bool:
    """True when an unauthenticated request to /Admin/* is properly blocked (401/403/login redirect)."""
    if resp.status_code in (401, 403):
        return True
    if is_login_redirect(resp):
        return True
    if resp.status_code == 200 and "/account/login" in resp.url.lower():
        return True
    return False


def http_request(
    session: requests.Session,
    method: str,
    url: str,
    *,
    allow_redirects: bool = False,
    timeout: int = 15,
    **kwargs: Any,
) -> requests.Response:
    """Execute HTTP request and fail loudly with actionable ConnectionError if unreachable."""
    kwargs.setdefault("verify", False)
    try:
        return session.request(method, url, allow_redirects=allow_redirects, timeout=timeout, **kwargs)
    except requests.RequestException as exc:
        raise ConnectionError(
            f"HTTP {method} {url} failed. Ensure Web_ChuongTrinh ASP.NET Core server is running. Error: {exc}"
        ) from exc


def resolve_effective_base_url(base_url: str) -> str:
    """Verify server reachability and follow a top-level HTTPS upgrade redirect if configured."""
    clean = base_url.rstrip("/")
    sess = requests.Session()
    sess.verify = False
    resp = http_request(sess, "GET", f"{clean}/", allow_redirects=False)
    if is_https_upgrade_redirect(resp):
        parsed = urlparse(resp.headers["Location"])
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return clean


def _select_form(doc: lxml_html.HtmlElement, action_hint: Optional[str] = None) -> Optional[lxml_html.HtmlElement]:
    forms = doc.xpath("//form")
    if not forms:
        return None
    if action_hint:
        hint_l = action_hint.lower()
        for form in forms:
            action = (form.get("action") or "").lower()
            if hint_l in action:
                return form
    # Prefer non-logout POST form
    for form in forms:
        action = (form.get("action") or "").lower()
        method = (form.get("method") or "get").lower()
        if "logout" not in action and method == "post":
            return form
    return forms[0]


def prepare_form_payload(
    html_text: str,
    desired_fields: dict[str, Any],
    *,
    action_hint: Optional[str] = None,
) -> tuple[Optional[str], dict[str, str]]:
    """Build POST form payload matching actual HTML input names (case-insensitive) + CSRF token."""
    token = extract_antiforgery_token(html_text)
    payload: dict[str, str] = {"__RequestVerificationToken": token}
    action_url: Optional[str] = None

    try:
        doc = lxml_html.fromstring(html_text)
        form = _select_form(doc, action_hint=action_hint)
        if form is not None:
            action_url = form.get("action") or None
            existing_names: list[str] = []
            for inp in form.xpath(".//input | .//select | .//textarea"):
                name = inp.get("name")
                if not name:
                    continue
                existing_names.append(name)
                tag = inp.tag.lower()
                itype = (inp.get("type") or "").lower()
                if tag == "input" and itype == "hidden":
                    if name == "__RequestVerificationToken":
                        payload[name] = inp.get("value") or token
                    elif name not in payload and inp.get("value") is not None:
                        # Skip ASP.NET checkbox trailing false unless checkbox is handled
                        if not any(
                            other.get("name") == name and (other.get("type") or "").lower() == "checkbox"
                            for other in form.xpath(".//input")
                        ):
                            payload[name] = inp.get("value") or ""
                elif tag == "input" and itype == "checkbox":
                    if inp.get("checked") is not None and name not in payload:
                        payload[name] = inp.get("value") or "true"
                elif tag == "input" and itype == "radio":
                    if inp.get("checked") is not None and name not in payload:
                        payload[name] = inp.get("value") or "on"
                elif tag == "textarea":
                    if name not in payload:
                        payload[name] = inp.text or ""
                elif tag == "select":
                    if name not in payload:
                        selected_opts = inp.xpath(".//option[@selected]")
                        if selected_opts:
                            opt = selected_opts[0]
                            opt_val = opt.get("value")
                            payload[name] = str(opt_val) if opt_val is not None else (opt.text or "").strip()
                        else:
                            non_disabled = inp.xpath(".//option[not(@disabled)]")
                            if non_disabled:
                                opt = non_disabled[0]
                                opt_val = opt.get("value")
                                payload[name] = str(opt_val) if opt_val is not None else (opt.text or "").strip()
                elif name not in payload:
                    val = inp.get("value")
                    if val is not None and itype not in ("submit", "button", "file"):
                        payload[name] = str(val)

            # Map desired fields case-insensitively or by suffix
            lower_map = {n.lower(): n for n in existing_names}
            for key, val in desired_fields.items():
                if val is None:
                    continue
                str_val = ("true" if val else "false") if isinstance(val, bool) else str(val)
                k_low = key.lower()
                if k_low in lower_map:
                    payload[lower_map[k_low]] = str_val
                else:
                    suffix_match = next(
                        (orig for orig in existing_names if orig.lower().endswith(f".{k_low}")),
                        None,
                    )
                    payload[suffix_match or key] = str_val
            return action_url, payload
    except Exception:  # noqa: BLE001
        pass

    for key, val in desired_fields.items():
        if val is not None:
            payload[key] = ("true" if val else "false") if isinstance(val, bool) else str(val)
    return action_url, payload


def http_login_admin(
    session: requests.Session,
    base_url: str,
    username: str,
    password: str,
) -> requests.Session:
    """Authenticate an ``requests.Session`` via ``/Account/Login`` and assert ``/Admin`` access."""
    session.verify = False
    login_url = f"{base_url}/Account/Login"
    get_resp = http_request(session, "GET", login_url, allow_redirects=True)
    assert get_resp.status_code == 200, f"GET {login_url} returned {get_resp.status_code}"

    action_url, payload = prepare_form_payload(
        get_resp.text,
        {"Username": username, "Password": password},
        action_hint="login",
    )
    post_url = urljoin(f"{base_url}/", action_url) if action_url else login_url
    post_resp = http_request(session, "POST", post_url, data=payload, allow_redirects=True)
    assert post_resp.status_code == 200, f"Login POST failed with HTTP {post_resp.status_code}"
    assert "/account/login" not in post_resp.url.lower(), (
        f"Admin login remained on login page ({post_resp.url}); check credentials or form fields"
    )

    admin_check = http_request(session, "GET", f"{base_url}/Admin", allow_redirects=False)
    assert admin_check.status_code == 200, (
        f"Expected HTTP 200 on /Admin after login, got {admin_check.status_code} "
        f"(Location={admin_check.headers.get('Location')})"
    )
    return session


def http_create_button(
    session: requests.Session,
    base_url: str,
    *,
    label: str,
    subtitle: str = "E2E Subtitle",
    badge_text: str = "",
    style_variant: str = "cyan-blue",
    display_order: int = 99,
    is_active: bool = True,
) -> requests.Response:
    get_resp = http_request(session, "GET", f"{base_url}/Admin/Buttons/Create", allow_redirects=True)
    assert get_resp.status_code == 200, f"GET /Admin/Buttons/Create returned {get_resp.status_code}"
    action_url, payload = prepare_form_payload(
        get_resp.text,
        {
            "Label": label,
            "Subtitle": subtitle,
            "BadgeText": badge_text,
            "StyleVariant": style_variant,
            "DisplayOrder": display_order,
            "IsActive": is_active,
        },
        action_hint="create",
    )
    post_url = urljoin(f"{base_url}/", action_url) if action_url else f"{base_url}/Admin/Buttons/Create"
    return http_request(session, "POST", post_url, data=payload, allow_redirects=True)


def http_edit_button(
    session: requests.Session,
    base_url: str,
    button_id: int,
    updates: dict[str, Any],
) -> requests.Response:
    edit_url = f"{base_url}/Admin/Buttons/Edit/{button_id}"
    get_resp = http_request(session, "GET", edit_url, allow_redirects=True)
    assert get_resp.status_code == 200, f"GET {edit_url} returned {get_resp.status_code}"
    action_url, payload = prepare_form_payload(get_resp.text, updates, action_hint="edit")
    post_url = urljoin(f"{base_url}/", action_url) if action_url else edit_url
    return http_request(session, "POST", post_url, data=payload, allow_redirects=True)


def http_delete_button(
    session: requests.Session,
    base_url: str,
    button_id: int,
    *,
    allow_redirects: bool = True,
) -> requests.Response:
    list_resp = http_request(session, "GET", f"{base_url}/Admin/Buttons", allow_redirects=True)
    assert list_resp.status_code == 200, f"GET /Admin/Buttons returned {list_resp.status_code}"
    token = extract_antiforgery_token(list_resp.text)
    return http_request(
        session,
        "POST",
        f"{base_url}/Admin/Buttons/Delete/{button_id}",
        data={"__RequestVerificationToken": token},
        allow_redirects=allow_redirects,
    )


def http_create_slide(
    session: requests.Session,
    base_url: str,
    *,
    title: str,
    subtitle: str = "E2E Slide",
    image_path: str = "",
    upload_file: Optional[Path] = None,
    display_order: int = 99,
    is_active: bool = True,
    content_type: str = "image/png",
) -> requests.Response:
    get_resp = http_request(session, "GET", f"{base_url}/Admin/Slides/Create", allow_redirects=True)
    assert get_resp.status_code == 200, f"GET /Admin/Slides/Create returned {get_resp.status_code}"
    action_url, payload = prepare_form_payload(
        get_resp.text,
        {
            "Title": title,
            "Subtitle": subtitle,
            "ImagePath": image_path,
            "DisplayOrder": display_order,
            "IsActive": is_active,
        },
        action_hint="create",
    )
    post_url = urljoin(f"{base_url}/", action_url) if action_url else f"{base_url}/Admin/Slides/Create"

    if upload_file is not None:
        # Discover file input name in form if present
        file_field = "imageFile"
        try:
            doc = lxml_html.fromstring(get_resp.text)
            file_inputs = doc.xpath("//input[@type='file']/@name")
            if file_inputs:
                file_field = str(file_inputs[0])
        except Exception:  # noqa: BLE001
            pass
        with upload_file.open("rb") as fh:
            files = {file_field: (upload_file.name, fh, content_type)}
            return http_request(session, "POST", post_url, data=payload, files=files, allow_redirects=True)

    return http_request(session, "POST", post_url, data=payload, allow_redirects=True)


def http_edit_slide(
    session: requests.Session,
    base_url: str,
    slide_id: int,
    updates: dict[str, Any],
) -> requests.Response:
    edit_url = f"{base_url}/Admin/Slides/Edit/{slide_id}"
    get_resp = http_request(session, "GET", edit_url, allow_redirects=True)
    assert get_resp.status_code == 200, f"GET {edit_url} returned {get_resp.status_code}"
    action_url, payload = prepare_form_payload(get_resp.text, updates, action_hint="edit")
    post_url = urljoin(f"{base_url}/", action_url) if action_url else edit_url
    return http_request(session, "POST", post_url, data=payload, allow_redirects=True)


def http_delete_slide(
    session: requests.Session,
    base_url: str,
    slide_id: int,
    *,
    allow_redirects: bool = True,
) -> requests.Response:
    list_resp = http_request(session, "GET", f"{base_url}/Admin/Slides", allow_redirects=True)
    assert list_resp.status_code == 200, f"GET /Admin/Slides returned {list_resp.status_code}"
    token = extract_antiforgery_token(list_resp.text)
    return http_request(
        session,
        "POST",
        f"{base_url}/Admin/Slides/Delete/{slide_id}",
        data={"__RequestVerificationToken": token},
        allow_redirects=allow_redirects,
    )


def http_create_block(
    session: requests.Session,
    base_url: str,
    page_id: int,
    *,
    block_type: str | int,
    title: str = "",
    content: str = "",
    media_url: str = "",
    link_url: str = "",
    link_label: str = "",
    display_order: int = 1,
    is_active: bool = True,
    upload_file: Optional[Path] = None,
    upload_content_type: str = "image/png",
) -> requests.Response:
    edit_page_resp = http_request(session, "GET", f"{base_url}/Admin/Pages/Edit/{page_id}", allow_redirects=True)
    assert edit_page_resp.status_code == 200, f"GET /Admin/Pages/Edit/{page_id} returned {edit_page_resp.status_code}"
    action_url, payload = prepare_form_payload(
        edit_page_resp.text,
        {
            "BlockType": block_type,
            "Title": title,
            "Content": content,
            "MediaUrl": media_url,
            "LinkUrl": link_url,
            "LinkLabel": link_label,
            "DisplayOrder": display_order,
            "IsActive": is_active,
        },
        action_hint="blocks/create",
    )
    post_url = (
        urljoin(f"{base_url}/", action_url)
        if action_url and "blocks/create" in action_url.lower()
        else f"{base_url}/Admin/Pages/{page_id}/Blocks/Create"
    )
    if upload_file is not None:
        file_field = "mediaFile"
        try:
            doc = lxml_html.fromstring(edit_page_resp.text)
            form = _select_form(doc, action_hint="blocks/create")
            if form is not None:
                f_inputs = form.xpath(".//input[@type='file']/@name")
                if f_inputs:
                    file_field = str(f_inputs[0])
        except Exception:  # noqa: BLE001
            pass
        with upload_file.open("rb") as fh:
            files = {file_field: (upload_file.name, fh, upload_content_type)}
            return http_request(session, "POST", post_url, data=payload, files=files, allow_redirects=True)
    return http_request(session, "POST", post_url, data=payload, allow_redirects=True)


def http_edit_block(
    session: requests.Session,
    base_url: str,
    page_id: int,
    block_id: int,
    updates: dict[str, Any],
) -> requests.Response:
    edit_page_resp = http_request(session, "GET", f"{base_url}/Admin/Pages/Edit/{page_id}", allow_redirects=True)
    assert edit_page_resp.status_code == 200, f"GET /Admin/Pages/Edit/{page_id} returned {edit_page_resp.status_code}"
    action_hint = f"blocks/edit/{block_id}"
    action_url, payload = prepare_form_payload(
        edit_page_resp.text,
        updates,
        action_hint=action_hint,
    )
    fallback_url = f"{base_url}/Admin/Pages/{page_id}/Blocks/Edit/{block_id}"
    if action_url and action_hint in action_url.lower():
        post_url = urljoin(f"{base_url}/", action_url)
    elif action_url:
        # Page had other forms (e.g., UpdateMeta / Blocks/Create) but no matching blocks/edit/{block_id} form:
        # avoid leaking unrelated form fields into the fallback POST.
        post_url = fallback_url
        clean_payload: dict[str, str] = {"__RequestVerificationToken": payload["__RequestVerificationToken"]}
        for k, v in updates.items():
            if v is not None:
                clean_payload[k] = ("true" if v else "false") if isinstance(v, bool) else str(v)
        payload = clean_payload
    else:
        post_url = fallback_url

    return http_request(
        session,
        "POST",
        post_url,
        data=payload,
        allow_redirects=True,
    )


def http_delete_block(
    session: requests.Session,
    base_url: str,
    page_id: int,
    block_id: int,
    *,
    allow_redirects: bool = True,
) -> requests.Response:
    edit_page_resp = http_request(session, "GET", f"{base_url}/Admin/Pages/Edit/{page_id}", allow_redirects=True)
    assert edit_page_resp.status_code == 200
    token = extract_antiforgery_token(edit_page_resp.text)
    return http_request(
        session,
        "POST",
        f"{base_url}/Admin/Pages/{page_id}/Blocks/Delete/{block_id}",
        data={"__RequestVerificationToken": token},
        allow_redirects=allow_redirects,
    )


def http_move_block(
    session: requests.Session,
    base_url: str,
    page_id: int,
    block_id: int,
    direction: str,
) -> requests.Response:
    edit_page_resp = http_request(session, "GET", f"{base_url}/Admin/Pages/Edit/{page_id}", allow_redirects=True)
    assert edit_page_resp.status_code == 200
    token = extract_antiforgery_token(edit_page_resp.text)
    return http_request(
        session,
        "POST",
        f"{base_url}/Admin/Pages/{page_id}/Blocks/Move/{block_id}",
        data={"__RequestVerificationToken": token, "direction": direction},
        allow_redirects=True,
    )


def ui_login_admin(
    page: Page,
    base_url: str,
    username: str,
    password: str,
    *,
    return_url: Optional[str] = None,
    expect_success: bool = True,
) -> None:
    """Log into /Account/Login via Playwright UI using resilient form selectors."""
    target = f"{base_url}/Account/Login"
    if return_url:
        from urllib.parse import quote  # noqa: PLC0415

        target = f"{target}?ReturnUrl={quote(return_url, safe='')}"
    page.goto(target, wait_until="networkidle", timeout=20000)

    user_input = page.locator(
        "input[name*='User' i]:visible, input[id*='User' i]:visible, input[type='text']:visible"
    ).first
    pass_input = page.locator("input[type='password']:visible").first
    submit_btn = page.locator("form button[type='submit']:visible, form input[type='submit']:visible").first

    user_input.fill(username)
    pass_input.fill(password)
    submit_btn.click()
    page.wait_for_load_state("networkidle", timeout=15000)

    if expect_success:
        assert "/account/login" not in page.url.lower(), (
            f"UI Admin login failed; remained on {page.url}"
        )


def ui_logout_admin(page: Page) -> None:
    """Trigger Logout POST button via Playwright UI."""
    logout_btn = page.locator(
        "form[action*='Logout' i] button[type='submit']:visible, "
        "form[action*='Logout' i] input[type='submit']:visible, "
        "button:has-text('Đăng xuất'):visible, button:has-text('Logout'):visible"
    ).first
    assert logout_btn.is_visible(), "Expected visible Logout button in Admin UI"
    logout_btn.click()
    page.wait_for_load_state("networkidle", timeout=15000)
