using System.Net;
using System.Text;
using System.Text.RegularExpressions;

namespace Web_ChuongTrinh.Services;

public sealed partial class ContentSanitizerService : IContentSanitizerService
{
    private static readonly HashSet<string> AllowedTags = new(StringComparer.OrdinalIgnoreCase)
    {
        "h1", "h2", "h3", "h4", "h5", "h6",
        "p", "br", "hr",
        "ul", "ol", "li",
        "strong", "b", "em", "i", "u", "s",
        "a", "img",
        "table", "thead", "tbody", "tr", "th", "td",
        "blockquote", "pre", "code", "div", "span"
    };

    private static readonly HashSet<string> VoidTags = new(StringComparer.OrdinalIgnoreCase)
    {
        "br", "hr", "img"
    };

    private static readonly HashSet<string> DropContentContainerTags = new(StringComparer.OrdinalIgnoreCase)
    {
        "script", "style", "object", "embed", "applet",
        "form", "textarea", "button", "select", "option",
        "svg", "math", "template", "noscript"
    };

    private static readonly HashSet<string> DropContentVoidTags = new(StringComparer.OrdinalIgnoreCase)
    {
        "input", "meta", "link", "base"
    };

    private static readonly HashSet<string> RawTextDropTags = new(StringComparer.OrdinalIgnoreCase)
    {
        "script", "style", "textarea"
    };

    private static readonly HashSet<string> AllowedRelTokens = new(StringComparer.OrdinalIgnoreCase)
    {
        "noopener", "noreferrer", "nofollow"
    };

    private static readonly HashSet<string> DimensionTags = new(StringComparer.OrdinalIgnoreCase)
    {
        "img", "table", "div", "span", "p"
    };

    [GeneratedRegex("^[A-Za-z0-9_-]{11}$", RegexOptions.CultureInvariant)]
    private static partial Regex YouTubeIdRegex();

    [GeneratedRegex("^/video/([0-9]{1,20})/?$", RegexOptions.CultureInvariant)]
    private static partial Regex VimeoPathRegex();

    [GeneratedRegex("^[A-Za-z0-9 _-]+$", RegexOptions.CultureInvariant)]
    private static partial Regex SafeCssClassRegex();

    [GeneratedRegex("^\\d{1,4}(?:px|%)?$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex SafeDimensionRegex();

    [GeneratedRegex("^\\d{1,4}$", RegexOptions.CultureInvariant)]
    private static partial Regex SafeDigitsRegex();

    public bool IsSafeUrl(string? url)
    {
        if (string.IsNullOrWhiteSpace(url))
        {
            return false;
        }

        var trimmed = url.Trim();
        foreach (var ch in trimmed)
        {
            if (ch <= '\x1F' || ch == '\x7F')
            {
                return false;
            }
        }

        if (trimmed.StartsWith('/'))
        {
            return !trimmed.StartsWith("//", StringComparison.Ordinal) && !trimmed.Contains('\\');
        }

        if (Uri.TryCreate(trimmed, UriKind.Absolute, out var uri))
        {
            return (uri.Scheme == Uri.UriSchemeHttp || uri.Scheme == Uri.UriSchemeHttps)
                && !string.IsNullOrWhiteSpace(uri.Host);
        }

        return false;
    }

    public string? ExtractYouTubeEmbedUrl(string? url)
    {
        if (string.IsNullOrWhiteSpace(url))
        {
            return null;
        }

        var trimmed = url.Trim();
        foreach (var ch in trimmed)
        {
            if (ch <= '\x1F' || ch == '\x7F')
            {
                return null;
            }
        }

        if (!Uri.TryCreate(trimmed, UriKind.Absolute, out var uri))
        {
            return null;
        }

        if (uri.Scheme != Uri.UriSchemeHttp && uri.Scheme != Uri.UriSchemeHttps)
        {
            return null;
        }

        var host = uri.Host.ToLowerInvariant();
        string? videoId = null;

        if (host is "youtu.be" or "www.youtu.be")
        {
            var segments = uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries);
            if (segments.Length >= 1)
            {
                videoId = Uri.UnescapeDataString(segments[0]);
            }
        }
        else if (host is "youtube.com" or "www.youtube.com" or "m.youtube.com" or "youtube-nocookie.com" or "www.youtube-nocookie.com")
        {
            var segments = uri.AbsolutePath.Split('/', StringSplitOptions.RemoveEmptyEntries);
            if (segments.Length >= 1 && segments[0].Equals("watch", StringComparison.OrdinalIgnoreCase))
            {
                videoId = ExtractQueryParam(uri.Query, "v");
            }
            else if (segments.Length >= 2 && segments[0].ToLowerInvariant() is "embed" or "shorts" or "live" or "v")
            {
                videoId = Uri.UnescapeDataString(segments[1]);
            }
        }

        if (string.IsNullOrEmpty(videoId) || !YouTubeIdRegex().IsMatch(videoId))
        {
            return null;
        }

        return $"https://www.youtube.com/embed/{videoId}";
    }

    public string SanitizeRichHtml(string? rawHtml)
    {
        if (string.IsNullOrEmpty(rawHtml))
        {
            return string.Empty;
        }

        var sb = new StringBuilder(rawHtml.Length);
        var i = 0;
        var len = rawHtml.Length;

        while (i < len)
        {
            var ltIndex = rawHtml.IndexOf('<', i);
            if (ltIndex < 0)
            {
                AppendEncodedText(sb, rawHtml[i..]);
                break;
            }

            if (ltIndex > i)
            {
                AppendEncodedText(sb, rawHtml[i..ltIndex]);
                i = ltIndex;
            }

            // Comment <!-- ... -->
            if (i + 3 < len && rawHtml[i + 1] == '!' && rawHtml[i + 2] == '-' && rawHtml[i + 3] == '-')
            {
                var commentEnd = rawHtml.IndexOf("-->", i + 4, StringComparison.Ordinal);
                i = commentEnd >= 0 ? commentEnd + 3 : len;
                continue;
            }

            // Declaration / processing instruction <!...> or <?...>
            if (i + 1 < len && (rawHtml[i + 1] == '!' || rawHtml[i + 1] == '?'))
            {
                var declEnd = rawHtml.IndexOf('>', i + 2);
                i = declEnd >= 0 ? declEnd + 1 : len;
                continue;
            }

            // Closing tag </name...>
            if (i + 1 < len && rawHtml[i + 1] == '/')
            {
                var nameStart = i + 2;
                if (nameStart >= len || !IsAsciiLetter(rawHtml[nameStart]))
                {
                    sb.Append("&lt;");
                    i++;
                    continue;
                }

                var nameEnd = nameStart;
                while (nameEnd < len && IsTagNameChar(rawHtml[nameEnd]))
                {
                    nameEnd++;
                }

                var closeTagName = rawHtml[nameStart..nameEnd].ToLowerInvariant();
                var tagEnd = FindTagClose(rawHtml, nameEnd);
                i = tagEnd >= 0 ? tagEnd + 1 : len;

                if (tagEnd >= 0 && AllowedTags.Contains(closeTagName) && !VoidTags.Contains(closeTagName))
                {
                    sb.Append("</").Append(closeTagName).Append('>');
                }

                continue;
            }

            // Opening tag <name ...>
            if (i + 1 >= len || !IsAsciiLetter(rawHtml[i + 1]))
            {
                sb.Append("&lt;");
                i++;
                continue;
            }

            var tagStart = i + 1;
            var tagNameEnd = tagStart;
            while (tagNameEnd < len && IsTagNameChar(rawHtml[tagNameEnd]))
            {
                tagNameEnd++;
            }

            var tagName = rawHtml[tagStart..tagNameEnd].ToLowerInvariant();
            var (attrs, selfClosing, afterTagIndex, closedProperly) = ParseAttributes(rawHtml, tagNameEnd);
            i = afterTagIndex;

            if (!closedProperly)
            {
                // Unclosed tag before EOF: discard malformed tag fragment
                break;
            }

            if (DropContentVoidTags.Contains(tagName))
            {
                continue;
            }

            if (DropContentContainerTags.Contains(tagName))
            {
                if (!selfClosing)
                {
                    i = SkipDroppedContainer(rawHtml, i, tagName);
                }

                continue;
            }

            if (tagName == "iframe")
            {
                if (!selfClosing)
                {
                    i = ConsumeClosingIframeIfPresent(rawHtml, i);
                }

                EmitSanitizedIframe(sb, attrs);
                continue;
            }

            if (AllowedTags.Contains(tagName))
            {
                EmitSanitizedAllowedTag(sb, tagName, attrs);
            }
            // Unknown tags: wrapper stripped, inner content continues to be tokenized
        }

        return sb.ToString();
    }

    private static (List<(string Name, string Value)> Attrs, bool SelfClosing, int NextIndex, bool ClosedProperly)
        ParseAttributes(string html, int pos)
    {
        var attrs = new List<(string Name, string Value)>();
        var len = html.Length;
        var selfClosing = false;

        while (pos < len)
        {
            while (pos < len && (char.IsWhiteSpace(html[pos]) || html[pos] == '/'))
            {
                if (html[pos] == '/' && pos + 1 < len && html[pos + 1] == '>')
                {
                    selfClosing = true;
                    return (attrs, selfClosing, pos + 2, true);
                }

                selfClosing = false;
                pos++;
            }

            if (pos >= len)
            {
                return (attrs, selfClosing, len, false);
            }

            if (html[pos] == '>')
            {
                return (attrs, selfClosing, pos + 1, true);
            }

            var attrNameStart = pos;
            while (pos < len && !char.IsWhiteSpace(html[pos]) && html[pos] != '=' && html[pos] != '>' && html[pos] != '/')
            {
                pos++;
            }

            var attrName = html[attrNameStart..pos].ToLowerInvariant();

            while (pos < len && char.IsWhiteSpace(html[pos]))
            {
                pos++;
            }

            var attrValue = string.Empty;
            if (pos < len && html[pos] == '=')
            {
                pos++; // skip '='
                while (pos < len && char.IsWhiteSpace(html[pos]))
                {
                    pos++;
                }

                if (pos < len && (html[pos] == '"' || html[pos] == '\''))
                {
                    var quote = html[pos++];
                    var valStart = pos;
                    while (pos < len && html[pos] != quote)
                    {
                        pos++;
                    }

                    attrValue = html[valStart..pos];
                    if (pos < len && html[pos] == quote)
                    {
                        pos++;
                    }
                    else
                    {
                        return (attrs, selfClosing, len, false);
                    }
                }
                else
                {
                    var valStart = pos;
                    while (pos < len && !char.IsWhiteSpace(html[pos]) && html[pos] != '>')
                    {
                        pos++;
                    }

                    attrValue = html[valStart..pos];
                }
            }

            if (!string.IsNullOrEmpty(attrName))
            {
                attrs.Add((attrName, attrValue));
            }
        }

        return (attrs, selfClosing, len, false);
    }

    private static int SkipDroppedContainer(string html, int pos, string tagName)
    {
        if (RawTextDropTags.Contains(tagName))
        {
            var idx = pos;
            while (idx < html.Length)
            {
                var closeIdx = html.IndexOf($"</{tagName}", idx, StringComparison.OrdinalIgnoreCase);
                if (closeIdx < 0)
                {
                    return html.Length;
                }

                var afterName = closeIdx + 2 + tagName.Length;
                if (afterName >= html.Length || html[afterName] == '>' || char.IsWhiteSpace(html[afterName]))
                {
                    var gt = html.IndexOf('>', afterName);
                    return gt >= 0 ? gt + 1 : html.Length;
                }

                idx = closeIdx + 2;
            }

            return html.Length;
        }

        var depth = 1;
        var len = html.Length;
        var i = pos;

        while (i < len && depth > 0)
        {
            var lt = html.IndexOf('<', i);
            if (lt < 0)
            {
                return len;
            }

            if (lt + 1 < len && html[lt + 1] == '/')
            {
                var ns = lt + 2;
                var ne = ns;
                while (ne < len && IsTagNameChar(html[ne]))
                {
                    ne++;
                }

                var name = html[ns..ne];
                var gt = FindTagClose(html, ne);
                i = gt >= 0 ? gt + 1 : len;

                if (name.Equals(tagName, StringComparison.OrdinalIgnoreCase))
                {
                    depth--;
                }
            }
            else if (lt + 1 < len && IsAsciiLetter(html[lt + 1]))
            {
                var ns = lt + 1;
                var ne = ns;
                while (ne < len && IsTagNameChar(html[ne]))
                {
                    ne++;
                }

                var name = html[ns..ne];
                var (_, sc, nextIdx, closed) = ParseAttributes(html, ne);
                i = closed ? nextIdx : len;

                if (closed && !sc && name.Equals(tagName, StringComparison.OrdinalIgnoreCase))
                {
                    depth++;
                }
            }
            else
            {
                i = lt + 1;
            }
        }

        return i;
    }

    private static int ConsumeClosingIframeIfPresent(string html, int pos)
    {
        var idx = pos;
        while (idx < html.Length)
        {
            var closeIdx = html.IndexOf("</iframe", idx, StringComparison.OrdinalIgnoreCase);
            if (closeIdx < 0)
            {
                // Unclosed <iframe>: do not swallow trailing HTML
                return pos;
            }

            var afterName = closeIdx + 8;
            if (afterName < html.Length && (html[afterName] == '>' || char.IsWhiteSpace(html[afterName])))
            {
                var gt = html.IndexOf('>', afterName);
                return gt >= 0 ? gt + 1 : pos;
            }

            idx = closeIdx + 8;
        }

        return pos;
    }

    private void EmitSanitizedIframe(StringBuilder sb, List<(string Name, string Value)> attrs)
    {
        string? rawSrc = null;
        string? title = null;
        string? width = null;
        string? height = null;

        foreach (var (name, value) in attrs)
        {
            switch (name)
            {
                case "src" when rawSrc is null:
                    rawSrc = WebUtility.HtmlDecode(value);
                    break;
                case "title" when title is null:
                    title = WebUtility.HtmlDecode(value);
                    break;
                case "width" when width is null:
                {
                    var decoded = WebUtility.HtmlDecode(value).Trim();
                    if (SafeDigitsRegex().IsMatch(decoded))
                    {
                        width = decoded;
                    }
                    break;
                }
                case "height" when height is null:
                {
                    var decoded = WebUtility.HtmlDecode(value).Trim();
                    if (SafeDigitsRegex().IsMatch(decoded))
                    {
                        height = decoded;
                    }
                    break;
                }
            }
        }

        var safeEmbedUrl = ExtractValidatedIframeEmbedUrl(rawSrc);
        if (safeEmbedUrl is null)
        {
            return;
        }

        sb.Append("<iframe src=\"");
        AppendEncodedAttr(sb, safeEmbedUrl);
        sb.Append('"');

        if (!string.IsNullOrWhiteSpace(title))
        {
            sb.Append(" title=\"");
            AppendEncodedAttr(sb, title.Trim());
            sb.Append('"');
        }

        if (width is not null)
        {
            sb.Append(" width=\"").Append(width).Append('"');
        }

        if (height is not null)
        {
            sb.Append(" height=\"").Append(height).Append('"');
        }

        sb.Append(" loading=\"lazy\" referrerpolicy=\"strict-origin-when-cross-origin\" allowfullscreen=\"allowfullscreen\"></iframe>");
    }

    private void EmitSanitizedAllowedTag(
        StringBuilder sb,
        string tagName,
        List<(string Name, string Value)> attrs)
    {
        var sanitizedAttrs = new Dictionary<string, string>(StringComparer.Ordinal);
        string? targetValue = null;
        var relTokens = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        foreach (var (name, rawValue) in attrs)
        {
            if (name.StartsWith("on", StringComparison.Ordinal)
                || name is "style" or "srcdoc" or "formaction"
                || name.StartsWith("data-", StringComparison.Ordinal))
            {
                continue;
            }

            var decoded = WebUtility.HtmlDecode(rawValue);

            if (name == "class")
            {
                var trimmed = decoded.Trim();
                if (!string.IsNullOrEmpty(trimmed) && SafeCssClassRegex().IsMatch(trimmed))
                {
                    sanitizedAttrs.TryAdd("class", trimmed);
                }
                continue;
            }

            if (name == "title")
            {
                sanitizedAttrs.TryAdd("title", decoded);
                continue;
            }

            if (tagName == "a")
            {
                switch (name)
                {
                    case "href" when !sanitizedAttrs.ContainsKey("href"):
                    {
                        var trimmedUrl = decoded.Trim();
                        if (IsSafeUrl(trimmedUrl))
                        {
                            sanitizedAttrs["href"] = trimmedUrl;
                        }
                        break;
                    }
                    case "target" when targetValue is null:
                    {
                        var t = decoded.Trim().ToLowerInvariant();
                        if (t is "_blank" or "_self")
                        {
                            targetValue = t;
                            sanitizedAttrs["target"] = t;
                        }
                        break;
                    }
                    case "rel":
                    {
                        foreach (var token in decoded.Split(' ', StringSplitOptions.RemoveEmptyEntries))
                        {
                            if (AllowedRelTokens.Contains(token))
                            {
                                relTokens.Add(token.ToLowerInvariant());
                            }
                        }
                        break;
                    }
                }

                continue;
            }

            if (tagName == "img")
            {
                switch (name)
                {
                    case "src" when !sanitizedAttrs.ContainsKey("src"):
                    {
                        var trimmedUrl = decoded.Trim();
                        if (IsSafeUrl(trimmedUrl))
                        {
                            sanitizedAttrs["src"] = trimmedUrl;
                        }
                        break;
                    }
                    case "alt" when !sanitizedAttrs.ContainsKey("alt"):
                        sanitizedAttrs["alt"] = decoded;
                        break;
                    case "width" or "height" when !sanitizedAttrs.ContainsKey(name):
                    {
                        var dim = decoded.Trim();
                        if (SafeDimensionRegex().IsMatch(dim))
                        {
                            sanitizedAttrs[name] = dim.ToLowerInvariant();
                        }
                        break;
                    }
                }

                continue;
            }

            if (tagName is "th" or "td" && name is "colspan" or "rowspan" && !sanitizedAttrs.ContainsKey(name))
            {
                if (int.TryParse(decoded.Trim(), out var span) && span >= 1 && span <= 99)
                {
                    sanitizedAttrs[name] = span.ToString();
                }

                continue;
            }

            if (DimensionTags.Contains(tagName) && name is "width" or "height" && !sanitizedAttrs.ContainsKey(name))
            {
                var dim = decoded.Trim();
                if (SafeDimensionRegex().IsMatch(dim))
                {
                    sanitizedAttrs[name] = dim.ToLowerInvariant();
                }
            }
        }

        if (tagName == "a")
        {
            if (targetValue == "_blank")
            {
                relTokens.Add("noopener");
                relTokens.Add("noreferrer");
            }

            if (relTokens.Count > 0)
            {
                sanitizedAttrs["rel"] = string.Join(' ', relTokens.OrderBy(t => t, StringComparer.Ordinal));
            }
        }

        sb.Append('<').Append(tagName);
        foreach (var (attrName, attrVal) in sanitizedAttrs)
        {
            sb.Append(' ').Append(attrName).Append("=\"");
            AppendEncodedAttr(sb, attrVal);
            sb.Append('"');
        }

        if (VoidTags.Contains(tagName))
        {
            sb.Append(" />");
        }
        else
        {
            sb.Append('>');
        }
    }

    private string? ExtractValidatedIframeEmbedUrl(string? url)
    {
        if (string.IsNullOrWhiteSpace(url))
        {
            return null;
        }

        var trimmed = url.Trim();
        foreach (var ch in trimmed)
        {
            if (ch <= '\x1F' || ch == '\x7F')
            {
                return null;
            }
        }

        if (!Uri.TryCreate(trimmed, UriKind.Absolute, out var uri))
        {
            return null;
        }

        if (uri.Scheme != Uri.UriSchemeHttps)
        {
            return null;
        }

        var host = uri.Host.ToLowerInvariant();
        if (host is "www.youtube.com" or "youtube.com" or "www.youtube-nocookie.com" or "youtube-nocookie.com")
        {
            if (!uri.AbsolutePath.StartsWith("/embed/", StringComparison.OrdinalIgnoreCase))
            {
                return null;
            }

            return ExtractYouTubeEmbedUrl(trimmed);
        }

        if (host == "player.vimeo.com")
        {
            var match = VimeoPathRegex().Match(uri.AbsolutePath);
            if (match.Success)
            {
                return $"https://player.vimeo.com/video/{match.Groups[1].Value}";
            }
        }

        return null;
    }

    private static string? ExtractQueryParam(string query, string paramName)
    {
        if (string.IsNullOrEmpty(query))
        {
            return null;
        }

        var trimmed = query.StartsWith('?') ? query[1..] : query;
        foreach (var part in trimmed.Split('&', StringSplitOptions.RemoveEmptyEntries))
        {
            var eqIdx = part.IndexOf('=');
            if (eqIdx <= 0)
            {
                continue;
            }

            var key = Uri.UnescapeDataString(part[..eqIdx]);
            if (key.Equals(paramName, StringComparison.OrdinalIgnoreCase))
            {
                return Uri.UnescapeDataString(part[(eqIdx + 1)..]);
            }
        }

        return null;
    }

    private static int FindTagClose(string html, int pos)
    {
        while (pos < html.Length)
        {
            var ch = html[pos];
            if (ch == '>')
            {
                return pos;
            }

            if (ch is '"' or '\'')
            {
                var q = ch;
                pos++;
                while (pos < html.Length && html[pos] != q)
                {
                    pos++;
                }
            }

            pos++;
        }

        return -1;
    }

    private static bool IsAsciiLetter(char ch)
        => ch is (>= 'a' and <= 'z') or (>= 'A' and <= 'Z');

    private static bool IsTagNameChar(char ch)
        => ch is (>= 'a' and <= 'z') or (>= 'A' and <= 'Z') or (>= '0' and <= '9') or '-';

    private static void AppendEncodedText(StringBuilder sb, string rawText)
    {
        var decoded = WebUtility.HtmlDecode(rawText);
        foreach (var ch in decoded)
        {
            switch (ch)
            {
                case '&':
                    sb.Append("&amp;");
                    break;
                case '<':
                    sb.Append("&lt;");
                    break;
                case '>':
                    sb.Append("&gt;");
                    break;
                default:
                    sb.Append(ch);
                    break;
            }
        }
    }

    private static void AppendEncodedAttr(StringBuilder sb, string value)
    {
        foreach (var ch in value)
        {
            switch (ch)
            {
                case '&':
                    sb.Append("&amp;");
                    break;
                case '<':
                    sb.Append("&lt;");
                    break;
                case '>':
                    sb.Append("&gt;");
                    break;
                case '"':
                    sb.Append("&quot;");
                    break;
                case '\'':
                    sb.Append("&#39;");
                    break;
                default:
                    sb.Append(ch);
                    break;
            }
        }
    }
}
