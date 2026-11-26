using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;
using Web_ChuongTrinh.Models.Entities;
using Web_ChuongTrinh.Models.ViewModels.Admin;
using Web_ChuongTrinh.Services;

namespace Web_ChuongTrinh.Controllers.Admin;

[Authorize(Roles = "Admin")]
[Route("Admin/Pages")]
public class AdminPagesController : Controller
{
    private readonly AppDbContext _db;
    private readonly IFileStorageService _fileStorage;
    private readonly IContentSanitizerService _sanitizer;
    private readonly ILogger<AdminPagesController> _logger;

    public AdminPagesController(
        AppDbContext db,
        IFileStorageService fileStorage,
        IContentSanitizerService sanitizer,
        ILogger<AdminPagesController> logger)
    {
        _db = db;
        _fileStorage = fileStorage;
        _sanitizer = sanitizer;
        _logger = logger;
    }

    [HttpGet("Edit/{id:int}")]
    public async Task<IActionResult> Edit(int id, CancellationToken ct)
    {
        var page = await _db.DynamicPages
            .AsNoTracking()
            .Include(p => p.HubButton)
            .Include(p => p.Blocks)
            .FirstOrDefaultAsync(p => p.Id == id, ct);

        if (page is null)
        {
            return NotFound();
        }

        var blocks = page.Blocks
            .OrderBy(b => b.DisplayOrder)
            .ThenBy(b => b.Id)
            .Select(b => new AdminBlockItemViewModel
            {
                Id = b.Id,
                BlockType = b.BlockType,
                Title = b.Title,
                Content = b.Content,
                MediaUrl = b.MediaUrl,
                LinkUrl = b.LinkUrl,
                LinkLabel = b.LinkLabel,
                DisplayOrder = b.DisplayOrder,
                IsActive = b.IsActive
            })
            .ToList();

        var vm = new AdminPageEditViewModel
        {
            PageId = page.Id,
            HubButtonId = page.HubButtonId,
            ButtonLabel = page.HubButton.Label,
            Slug = page.Slug,
            Title = page.Title,
            Description = page.Description,
            IsActive = page.IsActive,
            UpdatedAt = page.UpdatedAt,
            Blocks = blocks
        };

        return View("~/Views/Admin/Pages/Edit.cshtml", vm);
    }

    [HttpPost("UpdateMeta/{id:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> UpdateMeta(int id, AdminPageMetaInputModel model, CancellationToken ct)
    {
        var page = await _db.DynamicPages.FirstOrDefaultAsync(p => p.Id == id, ct);
        if (page is null)
        {
            return NotFound();
        }

        model.Title = model.Title?.Trim() ?? string.Empty;
        if (string.IsNullOrWhiteSpace(model.Title) || !ModelState.IsValid)
        {
            TempData["ErrorMessage"] = "Tiêu đề trang không hợp lệ hoặc vượt quá độ dài cho phép.";
            return RedirectToAction(nameof(Edit), new { id });
        }

        page.Title = model.Title;
        page.Description = string.IsNullOrWhiteSpace(model.Description) ? null : model.Description.Trim();
        page.IsActive = model.IsActive;
        page.UpdatedAt = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        TempData["SuccessMessage"] = "Đã cập nhật thông tin trang.";
        return RedirectToAction(nameof(Edit), new { id });
    }

    [HttpPost("{pageId:int}/Blocks/Create")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> CreateBlock(int pageId, AdminBlockFormViewModel model, IFormFile? mediaFile, CancellationToken ct)
    {
        var page = await _db.DynamicPages.FirstOrDefaultAsync(p => p.Id == pageId, ct);
        if (page is null)
        {
            return NotFound();
        }

        if (!Enum.IsDefined(typeof(BlockType), model.BlockType) || !ModelState.IsValid)
        {
            TempData["ErrorMessage"] = "Dữ liệu khối nội dung không hợp lệ hoặc vượt quá độ dài cho phép.";
            return RedirectToAction(nameof(Edit), new { id = pageId });
        }

        string? uploadedPath = null;
        string? resolvedMediaUrl = null;
        var hasUploadedFile = mediaFile is not null && (mediaFile.Length > 0 || !string.IsNullOrWhiteSpace(mediaFile.FileName));

        if (hasUploadedFile)
        {
            try
            {
                uploadedPath = model.BlockType == BlockType.Image
                    ? await _fileStorage.SaveImageAsync(mediaFile!, "blocks", ct)
                    : await _fileStorage.SaveMediaAsync(mediaFile!, "blocks", ct);
                resolvedMediaUrl = uploadedPath;
            }
            catch (ArgumentException ex)
            {
                TempData["ErrorMessage"] = ex.Message;
                return RedirectToAction(nameof(Edit), new { id = pageId });
            }
        }
        else if (!string.IsNullOrWhiteSpace(model.MediaUrl))
        {
            var trimmedMedia = model.MediaUrl.Trim();
            if (!_sanitizer.IsSafeUrl(trimmedMedia))
            {
                TempData["ErrorMessage"] = "Đường dẫn media không an toàn hoặc không hợp lệ.";
                return RedirectToAction(nameof(Edit), new { id = pageId });
            }
            resolvedMediaUrl = trimmedMedia;
        }

        string? resolvedLinkUrl = null;
        if (!string.IsNullOrWhiteSpace(model.LinkUrl))
        {
            var trimmedLink = model.LinkUrl.Trim();
            if (!_sanitizer.IsSafeUrl(trimmedLink))
            {
                if (uploadedPath is not null)
                {
                    _fileStorage.DeleteUploadedFileIfLocal(uploadedPath);
                }
                TempData["ErrorMessage"] = "Đường dẫn liên kết không an toàn hoặc không hợp lệ.";
                return RedirectToAction(nameof(Edit), new { id = pageId });
            }
            resolvedLinkUrl = trimmedLink;
        }

        var resolvedContent = model.BlockType == BlockType.FreeformHtml
            ? _sanitizer.SanitizeRichHtml(model.Content)
            : (string.IsNullOrWhiteSpace(model.Content) ? null : model.Content.Trim());

        var block = new PageBlock
        {
            DynamicPageId = pageId,
            BlockType = model.BlockType,
            Title = string.IsNullOrWhiteSpace(model.Title) ? null : model.Title.Trim(),
            Content = resolvedContent,
            MediaUrl = resolvedMediaUrl,
            LinkUrl = resolvedLinkUrl,
            LinkLabel = string.IsNullOrWhiteSpace(model.LinkLabel) ? null : model.LinkLabel.Trim(),
            DisplayOrder = model.DisplayOrder,
            IsActive = model.IsActive,
            CreatedAt = DateTime.UtcNow
        };

        try
        {
            _db.PageBlocks.Add(block);
            page.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            if (uploadedPath is not null)
            {
                _fileStorage.DeleteUploadedFileIfLocal(uploadedPath);
            }
            _logger.LogError(ex, "Failed to create block for page {PageId}", pageId);
            throw;
        }

        TempData["SuccessMessage"] = "Đã thêm khối nội dung mới.";
        return RedirectToAction(nameof(Edit), new { id = pageId });
    }

    [HttpPost("{pageId:int}/Blocks/Edit/{blockId:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> EditBlock(int pageId, int blockId, AdminBlockFormViewModel model, IFormFile? mediaFile, CancellationToken ct)
    {
        var block = await _db.PageBlocks
            .Include(b => b.DynamicPage)
            .FirstOrDefaultAsync(b => b.Id == blockId && b.DynamicPageId == pageId, ct);

        if (block is null)
        {
            return NotFound();
        }

        if (!Enum.IsDefined(typeof(BlockType), model.BlockType) || !ModelState.IsValid)
        {
            TempData["ErrorMessage"] = "Dữ liệu khối nội dung không hợp lệ hoặc vượt quá độ dài cho phép.";
            return RedirectToAction(nameof(Edit), new { id = pageId });
        }

        var oldMediaUrl = block.MediaUrl;
        string? uploadedPath = null;
        string? resolvedMediaUrl;

        var hasUploadedFile = mediaFile is not null && (mediaFile.Length > 0 || !string.IsNullOrWhiteSpace(mediaFile.FileName));
        if (hasUploadedFile)
        {
            try
            {
                uploadedPath = model.BlockType == BlockType.Image
                    ? await _fileStorage.SaveImageAsync(mediaFile!, "blocks", ct)
                    : await _fileStorage.SaveMediaAsync(mediaFile!, "blocks", ct);
                resolvedMediaUrl = uploadedPath;
            }
            catch (ArgumentException ex)
            {
                TempData["ErrorMessage"] = ex.Message;
                return RedirectToAction(nameof(Edit), new { id = pageId });
            }
        }
        else if (!Request.Form.ContainsKey(nameof(model.MediaUrl)))
        {
            resolvedMediaUrl = oldMediaUrl;
        }
        else if (!string.IsNullOrWhiteSpace(model.MediaUrl))
        {
            var trimmedMedia = model.MediaUrl.Trim();
            if (!_sanitizer.IsSafeUrl(trimmedMedia))
            {
                TempData["ErrorMessage"] = "Đường dẫn media không an toàn hoặc không hợp lệ.";
                return RedirectToAction(nameof(Edit), new { id = pageId });
            }
            resolvedMediaUrl = trimmedMedia;
        }
        else
        {
            resolvedMediaUrl = null;
        }

        string? resolvedLinkUrl = null;
        if (!string.IsNullOrWhiteSpace(model.LinkUrl))
        {
            var trimmedLink = model.LinkUrl.Trim();
            if (!_sanitizer.IsSafeUrl(trimmedLink))
            {
                if (uploadedPath is not null)
                {
                    _fileStorage.DeleteUploadedFileIfLocal(uploadedPath);
                }
                TempData["ErrorMessage"] = "Đường dẫn liên kết không an toàn hoặc không hợp lệ.";
                return RedirectToAction(nameof(Edit), new { id = pageId });
            }
            resolvedLinkUrl = trimmedLink;
        }

        var resolvedContent = model.BlockType == BlockType.FreeformHtml
            ? _sanitizer.SanitizeRichHtml(model.Content)
            : (string.IsNullOrWhiteSpace(model.Content) ? null : model.Content.Trim());

        block.BlockType = model.BlockType;
        block.Title = string.IsNullOrWhiteSpace(model.Title) ? null : model.Title.Trim();
        block.Content = resolvedContent;
        block.MediaUrl = resolvedMediaUrl;
        block.LinkUrl = resolvedLinkUrl;
        block.LinkLabel = string.IsNullOrWhiteSpace(model.LinkLabel) ? null : model.LinkLabel.Trim();
        block.DisplayOrder = model.DisplayOrder;
        block.IsActive = model.IsActive;
        block.DynamicPage.UpdatedAt = DateTime.UtcNow;

        try
        {
            await _db.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            if (uploadedPath is not null)
            {
                _fileStorage.DeleteUploadedFileIfLocal(uploadedPath);
            }
            _logger.LogError(ex, "Failed to edit block {BlockId} on page {PageId}", blockId, pageId);
            throw;
        }

        if (!string.Equals(oldMediaUrl, block.MediaUrl, StringComparison.OrdinalIgnoreCase))
        {
            _fileStorage.DeleteUploadedFileIfLocal(oldMediaUrl);
        }

        TempData["SuccessMessage"] = "Đã cập nhật khối nội dung.";
        return RedirectToAction(nameof(Edit), new { id = pageId });
    }

    [HttpPost("{pageId:int}/Blocks/Delete/{blockId:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> DeleteBlock(int pageId, int blockId, CancellationToken ct)
    {
        var block = await _db.PageBlocks
            .Include(b => b.DynamicPage)
            .FirstOrDefaultAsync(b => b.Id == blockId && b.DynamicPageId == pageId, ct);

        if (block is null)
        {
            return NotFound();
        }

        var oldMediaUrl = block.MediaUrl;
        block.DynamicPage.UpdatedAt = DateTime.UtcNow;
        _db.PageBlocks.Remove(block);
        await _db.SaveChangesAsync(ct);

        _fileStorage.DeleteUploadedFileIfLocal(oldMediaUrl);

        TempData["SuccessMessage"] = "Đã xóa khối nội dung.";
        return RedirectToAction(nameof(Edit), new { id = pageId });
    }

    [HttpPost("{pageId:int}/Blocks/Move/{blockId:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> MoveBlock(int pageId, int blockId, string? direction, CancellationToken ct)
    {
        var page = await _db.DynamicPages.FirstOrDefaultAsync(p => p.Id == pageId, ct);
        if (page is null)
        {
            return NotFound();
        }

        var blocks = await _db.PageBlocks
            .Where(b => b.DynamicPageId == pageId)
            .OrderBy(b => b.DisplayOrder)
            .ThenBy(b => b.Id)
            .ToListAsync(ct);

        var idx = blocks.FindIndex(b => b.Id == blockId);
        if (idx < 0)
        {
            return NotFound();
        }

        var dir = direction?.Trim().ToLowerInvariant();
        if (dir == "up" && idx > 0)
        {
            (blocks[idx - 1], blocks[idx]) = (blocks[idx], blocks[idx - 1]);
        }
        else if (dir == "down" && idx < blocks.Count - 1)
        {
            (blocks[idx + 1], blocks[idx]) = (blocks[idx], blocks[idx + 1]);
        }
        else
        {
            return RedirectToAction(nameof(Edit), new { id = pageId });
        }

        for (var i = 0; i < blocks.Count; i++)
        {
            blocks[i].DisplayOrder = i + 1;
        }

        page.UpdatedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync(ct);

        TempData["SuccessMessage"] = "Đã cập nhật thứ tự khối nội dung.";
        return RedirectToAction(nameof(Edit), new { id = pageId });
    }
}
