using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;
using Web_ChuongTrinh.Models.Entities;
using Web_ChuongTrinh.Models.ViewModels;

namespace Web_ChuongTrinh.Controllers;

public class AccountController : Controller
{
    private const string InvalidCredentialsMessage = "Tên đăng nhập hoặc mật khẩu không chính xác.";

    private readonly AppDbContext _db;
    private readonly IPasswordHasher<AdminUser> _passwordHasher;
    private readonly ILogger<AccountController> _logger;

    public AccountController(
        AppDbContext db,
        IPasswordHasher<AdminUser> passwordHasher,
        ILogger<AccountController> logger)
    {
        _db = db;
        _passwordHasher = passwordHasher;
        _logger = logger;
    }

    [HttpGet]
    [AllowAnonymous]
    public IActionResult Login(string? returnUrl = null)
    {
        var safeReturnUrl = NormalizeLocalUrl(returnUrl);
        if (!string.Equals(returnUrl, safeReturnUrl, StringComparison.Ordinal))
        {
            ModelState.Remove(nameof(LoginViewModel.ReturnUrl));
        }

        if (User.Identity?.IsAuthenticated == true)
        {
            if (User.IsInRole("Admin"))
            {
                return safeReturnUrl is not null ? LocalRedirect(safeReturnUrl) : Redirect("/Admin");
            }

            ViewData["NonAdminNotice"] = "Tài khoản hiện tại không có quyền Quản trị viên. Vui lòng đăng nhập bằng tài khoản Admin.";
        }

        return View(new LoginViewModel { ReturnUrl = safeReturnUrl });
    }

    [HttpPost]
    [AllowAnonymous]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Login(LoginViewModel model, CancellationToken ct)
    {
        var rawReturnUrl = model.ReturnUrl;
        model.ReturnUrl = NormalizeLocalUrl(rawReturnUrl);
        if (!string.Equals(rawReturnUrl, model.ReturnUrl, StringComparison.Ordinal))
        {
            ModelState.Remove(nameof(model.ReturnUrl));
        }

        if (!ModelState.IsValid)
        {
            ClearPassword(model);
            return View(model);
        }

        var username = model.Username.Trim();
        var user = await _db.AdminUsers.FirstOrDefaultAsync(u => u.Username == username, ct);

        if (user is null || !user.IsActive)
        {
            _logger.LogWarning("Failed login attempt for unknown or inactive username {Username}", username);
            ModelState.AddModelError(string.Empty, InvalidCredentialsMessage);
            ClearPassword(model);
            return View(model);
        }

        var verification = _passwordHasher.VerifyHashedPassword(user, user.PasswordHash, model.Password);
        if (verification == PasswordVerificationResult.Failed)
        {
            _logger.LogWarning("Failed login attempt due to invalid password for username {Username}", username);
            ModelState.AddModelError(string.Empty, InvalidCredentialsMessage);
            ClearPassword(model);
            return View(model);
        }

        if (verification == PasswordVerificationResult.SuccessRehashNeeded)
        {
            user.PasswordHash = _passwordHasher.HashPassword(user, model.Password);
            await _db.SaveChangesAsync(ct);
        }

        var claims = new List<Claim>
        {
            new(ClaimTypes.NameIdentifier, user.Id.ToString()),
            new(ClaimTypes.Name, user.Username),
            new("DisplayName", user.DisplayName),
            new(ClaimTypes.Role, user.Role)
        };

        var identity = new ClaimsIdentity(claims, CookieAuthenticationDefaults.AuthenticationScheme);
        var principal = new ClaimsPrincipal(identity);
        var authProperties = new AuthenticationProperties
        {
            IsPersistent = model.RememberMe,
            AllowRefresh = true,
            ExpiresUtc = DateTimeOffset.UtcNow.AddHours(8)
        };

        await HttpContext.SignInAsync(
            CookieAuthenticationDefaults.AuthenticationScheme,
            principal,
            authProperties);

        _logger.LogInformation("User {Username} signed in successfully", user.Username);

        return model.ReturnUrl is not null
            ? LocalRedirect(model.ReturnUrl)
            : Redirect("/Admin");
    }

    [HttpPost]
    [Authorize]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Logout()
    {
        await HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
        return Redirect("/");
    }

    [HttpGet]
    [AllowAnonymous]
    public IActionResult AccessDenied(string? returnUrl = null)
    {
        Response.StatusCode = StatusCodes.Status403Forbidden;
        ViewData["ReturnUrl"] = NormalizeLocalUrl(returnUrl);
        return View();
    }

    private string? NormalizeLocalUrl(string? url)
    {
        if (!string.IsNullOrWhiteSpace(url) && Url.IsLocalUrl(url))
        {
            return url;
        }

        return null;
    }

    private void ClearPassword(LoginViewModel model)
    {
        model.Password = string.Empty;
        ModelState.Remove(nameof(model.Password));
    }
}
