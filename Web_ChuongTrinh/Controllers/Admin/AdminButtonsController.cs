using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;
using Web_ChuongTrinh.Models.Entities;
using Web_ChuongTrinh.Models.ViewModels.Admin;
using Web_ChuongTrinh.Services;

namespace Web_ChuongTrinh.Controllers.Admin;

[Authorize(Roles = "Admin")]
[Route("Admin/Buttons")]
public class AdminButtonsController : Controller
{
    private readonly AppDbContext _db;
    private readonly ISlugService _slugService;
    private readonly IFileStorageService _fileStorage;
    private readonly ILogger<AdminButtonsController> _logger;

    public AdminButtonsController(
        AppDbContext db,
        ISlugService slugService,
        IFileStorageService fileStorage,
        ILogger<AdminButtonsController> logger)
    {
        _db = db;
        _slugService = slugService;
        _fileStorage = fileStorage;
        _logger = logger;
    }

    private static string NormalizeStyleVariant(string? variant) =>
        variant?.Trim().ToLowerInvariant() switch
        {
            "cyan-blue" => "cyan-blue",
            "blue-purple" => "blue-purple",
            "green" => "green",
            _ => "cyan-blue"
        };

    private static bool IsUniqueConstraintViolation(DbUpdateException ex) =>
        ex.InnerException is SqlException sqlEx && (sqlEx.Number == 2601 || sqlEx.Number == 2627);

    [HttpGet("")]
    public async Task<IActionResult> Index(CancellationToken ct)
    {
        var items = await _db.HubButtons
            .AsNoTracking()
            .OrderBy(b => b.DisplayOrder)
            .ThenBy(b => b.Id)
            .Select(b => new AdminButtonListItemViewModel
            {
                Id = b.Id,
                Label = b.Label,
                Subtitle = b.Subtitle,
                BadgeText = b.BadgeText,
                StyleVariant = b.StyleVariant,
                DisplayOrder = b.DisplayOrder,
                IsActive = b.IsActive,
                PageId = b.DynamicPage != null ? b.DynamicPage.Id : null,
                PageSlug = b.DynamicPage != null ? b.DynamicPage.Slug : null,
                PageTitle = b.DynamicPage != null ? b.DynamicPage.Title : null,
                BlockCount = b.DynamicPage != null ? b.DynamicPage.Blocks.Count : 0
            })
            .ToListAsync(ct);

        return View("~/Views/Admin/Buttons/Index.cshtml", items);
    }

    [HttpGet("Create")]
    public IActionResult Create()
    {
        return View("~/Views/Admin/Buttons/Create.cshtml", new AdminButtonFormViewModel
        {
            StyleVariant = "cyan-blue",
            DisplayOrder = 1,
            IsActive = true
        });
    }

    [HttpPost("Create")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Create(AdminButtonFormViewModel model, CancellationToken ct)
    {
        model.Label = model.Label?.Trim() ?? string.Empty;
        if (string.IsNullOrWhiteSpace(model.Label))
        {
            ModelState.AddModelError(nameof(model.Label), "Vui lòng nhập nhãn nút.");
        }

        if (!ModelState.IsValid)
        {
            return View("~/Views/Admin/Buttons/Create.cshtml", model);
        }

        var variant = NormalizeStyleVariant(model.StyleVariant);
        var subtitle = string.IsNullOrWhiteSpace(model.Subtitle) ? null : model.Subtitle.Trim();
        var badgeText = string.IsNullOrWhiteSpace(model.BadgeText) ? null : model.BadgeText.Trim();

        int createdPageId = 0;
        const int maxAttempts = 3;

        for (var attempt = 1; ; attempt++)
        {
            try
            {
                var strategy = _db.Database.CreateExecutionStrategy();
                await strategy.ExecuteAsync(async () =>
                {
                    await using var tx = await _db.Database.BeginTransactionAsync(ct);
                    var now = DateTime.UtcNow;
                    var slug = await _slugService.GenerateUniquePageSlugAsync(model.Label, ct: ct);

                    var button = new HubButton
                    {
                        Label = model.Label,
                        Subtitle = subtitle,
                        BadgeText = badgeText,
                        StyleVariant = variant,
                        DisplayOrder = model.DisplayOrder,
                        IsActive = model.IsActive,
                        CreatedAt = now,
                        DynamicPage = new DynamicPage
                        {
                            Title = model.Label,
                            Slug = slug,
                            IsActive = model.IsActive,
                            CreatedAt = now,
                            UpdatedAt = now
                        }
                    };

                    _db.HubButtons.Add(button);
                    await _db.SaveChangesAsync(ct);
                    await tx.CommitAsync(ct);
                    createdPageId = button.DynamicPage.Id;
                });
                break;
            }
            catch (DbUpdateException ex) when (attempt < maxAttempts && IsUniqueConstraintViolation(ex))
            {
                _db.ChangeTracker.Clear();
                _logger.LogWarning(ex, "Slug collision on button creation (attempt {Attempt}), retrying", attempt);
            }
        }

        TempData["SuccessMessage"] = "Đã tạo nút và trang nội dung tương ứng.";
        return RedirectToAction("Edit", "AdminPages", new { id = createdPageId });
    }

    [HttpGet("Edit/{id:int}")]
    public async Task<IActionResult> Edit(int id, CancellationToken ct)
    {
        var button = await _db.HubButtons
            .AsNoTracking()
            .Include(b => b.DynamicPage)
            .FirstOrDefaultAsync(b => b.Id == id, ct);

        if (button is null)
        {
            return NotFound();
        }

        var vm = new AdminButtonFormViewModel
        {
            Id = button.Id,
            Label = button.Label,
            Subtitle = button.Subtitle,
            BadgeText = button.BadgeText,
            StyleVariant = button.StyleVariant,
            DisplayOrder = button.DisplayOrder,
            IsActive = button.IsActive,
            PageId = button.DynamicPage?.Id,
            PageSlug = button.DynamicPage?.Slug
        };

        return View("~/Views/Admin/Buttons/Edit.cshtml", vm);
    }

    [HttpPost("Edit/{id:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Edit(int id, AdminButtonFormViewModel model, CancellationToken ct)
    {
        var button = await _db.HubButtons
            .Include(b => b.DynamicPage)
            .FirstOrDefaultAsync(b => b.Id == id, ct);

        if (button is null)
        {
            return NotFound();
        }

        model.Id = id;
        model.PageId = button.DynamicPage?.Id;
        model.PageSlug = button.DynamicPage?.Slug;

        model.Label = model.Label?.Trim() ?? string.Empty;
        if (string.IsNullOrWhiteSpace(model.Label))
        {
            ModelState.AddModelError(nameof(model.Label), "Vui lòng nhập nhãn nút.");
        }

        if (!ModelState.IsValid)
        {
            return View("~/Views/Admin/Buttons/Edit.cshtml", model);
        }

        button.Label = model.Label;
        button.Subtitle = string.IsNullOrWhiteSpace(model.Subtitle) ? null : model.Subtitle.Trim();
        button.BadgeText = string.IsNullOrWhiteSpace(model.BadgeText) ? null : model.BadgeText.Trim();
        button.StyleVariant = NormalizeStyleVariant(model.StyleVariant);
        button.DisplayOrder = model.DisplayOrder;
        button.IsActive = model.IsActive;

        // Sync visibility/timestamp with linked DynamicPage without mutating Slug
        if (button.DynamicPage is not null)
        {
            button.DynamicPage.IsActive = button.IsActive;
            button.DynamicPage.UpdatedAt = DateTime.UtcNow;
        }

        await _db.SaveChangesAsync(ct);

        TempData["SuccessMessage"] = "Đã cập nhật nút điều hướng.";
        return RedirectToAction(nameof(Index));
    }

    [HttpPost("Delete/{id:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Delete(int id, CancellationToken ct)
    {
        var button = await _db.HubButtons
            .Include(b => b.DynamicPage!)
                .ThenInclude(p => p.Blocks)
            .FirstOrDefaultAsync(b => b.Id == id, ct);

        if (button is null)
        {
            return NotFound();
        }

        var mediaUrls = button.DynamicPage?.Blocks
            .Select(b => b.MediaUrl)
            .Where(u => !string.IsNullOrWhiteSpace(u))
            .ToList() ?? [];

        _db.HubButtons.Remove(button);
        await _db.SaveChangesAsync(ct);

        foreach (var url in mediaUrls)
        {
            _fileStorage.DeleteUploadedFileIfLocal(url);
        }

        TempData["SuccessMessage"] = "Đã xóa nút và trang liên kết.";
        return RedirectToAction(nameof(Index));
    }
}
