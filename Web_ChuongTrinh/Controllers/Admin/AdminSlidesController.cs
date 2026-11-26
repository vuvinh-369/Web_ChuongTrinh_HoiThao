using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;
using Web_ChuongTrinh.Models.Entities;
using Web_ChuongTrinh.Models.ViewModels.Admin;
using Web_ChuongTrinh.Services;

namespace Web_ChuongTrinh.Controllers.Admin;

[Authorize(Roles = "Admin")]
[Route("Admin/Slides")]
public class AdminSlidesController : Controller
{
    private readonly AppDbContext _db;
    private readonly IFileStorageService _fileStorage;
    private readonly IContentSanitizerService _sanitizer;
    private readonly ILogger<AdminSlidesController> _logger;

    public AdminSlidesController(
        AppDbContext db,
        IFileStorageService fileStorage,
        IContentSanitizerService sanitizer,
        ILogger<AdminSlidesController> logger)
    {
        _db = db;
        _fileStorage = fileStorage;
        _sanitizer = sanitizer;
        _logger = logger;
    }

    [HttpGet("")]
    public async Task<IActionResult> Index(CancellationToken ct)
    {
        var items = await _db.HomeSlides
            .AsNoTracking()
            .OrderBy(s => s.DisplayOrder)
            .ThenBy(s => s.Id)
            .Select(s => new AdminSlideListItemViewModel
            {
                Id = s.Id,
                Title = s.Title,
                Subtitle = s.Subtitle,
                ImagePath = s.ImagePath,
                DisplayOrder = s.DisplayOrder,
                IsActive = s.IsActive,
                CreatedAt = s.CreatedAt
            })
            .ToListAsync(ct);

        return View("~/Views/Admin/Slides/Index.cshtml", items);
    }

    [HttpGet("Create")]
    public IActionResult Create()
    {
        return View("~/Views/Admin/Slides/Create.cshtml", new AdminSlideFormViewModel
        {
            DisplayOrder = 1,
            IsActive = true
        });
    }

    [HttpPost("Create")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Create(AdminSlideFormViewModel model, IFormFile? imageFile, CancellationToken ct)
    {
        model.Title = model.Title?.Trim() ?? string.Empty;
        if (string.IsNullOrWhiteSpace(model.Title))
        {
            ModelState.AddModelError(nameof(model.Title), "Vui lòng nhập tiêu đề slide.");
        }

        if (!ModelState.IsValid)
        {
            return View("~/Views/Admin/Slides/Create.cshtml", model);
        }

        string? uploadedPath = null;
        string resolvedImagePath;

        var hasUploadedFile = imageFile is not null && (imageFile.Length > 0 || !string.IsNullOrWhiteSpace(imageFile.FileName));
        if (hasUploadedFile)
        {
            try
            {
                uploadedPath = await _fileStorage.SaveImageAsync(imageFile!, "slides", ct);
                resolvedImagePath = uploadedPath;
            }
            catch (ArgumentException ex)
            {
                ModelState.AddModelError(nameof(model.ImagePath), ex.Message);
                return View("~/Views/Admin/Slides/Create.cshtml", model);
            }
        }
        else
        {
            var url = model.ImagePath?.Trim();
            if (string.IsNullOrWhiteSpace(url))
            {
                ModelState.AddModelError(nameof(model.ImagePath), "Vui lòng tải lên tệp ảnh hoặc nhập đường dẫn ảnh hợp lệ.");
                return View("~/Views/Admin/Slides/Create.cshtml", model);
            }

            if (!_sanitizer.IsSafeUrl(url))
            {
                ModelState.AddModelError(nameof(model.ImagePath), "Đường dẫn ảnh không hợp lệ hoặc không an toàn.");
                return View("~/Views/Admin/Slides/Create.cshtml", model);
            }

            resolvedImagePath = url;
        }

        var slide = new HomeSlide
        {
            Title = model.Title,
            Subtitle = string.IsNullOrWhiteSpace(model.Subtitle) ? null : model.Subtitle.Trim(),
            ImagePath = resolvedImagePath,
            DisplayOrder = model.DisplayOrder,
            IsActive = model.IsActive,
            CreatedAt = DateTime.UtcNow
        };

        try
        {
            _db.HomeSlides.Add(slide);
            await _db.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            if (uploadedPath is not null)
            {
                _fileStorage.DeleteUploadedFileIfLocal(uploadedPath);
            }
            _logger.LogError(ex, "Failed to create HomeSlide");
            throw;
        }

        TempData["SuccessMessage"] = "Đã thêm slide mới.";
        return RedirectToAction(nameof(Index));
    }

    [HttpGet("Edit/{id:int}")]
    public async Task<IActionResult> Edit(int id, CancellationToken ct)
    {
        var slide = await _db.HomeSlides
            .AsNoTracking()
            .FirstOrDefaultAsync(s => s.Id == id, ct);

        if (slide is null)
        {
            return NotFound();
        }

        var vm = new AdminSlideFormViewModel
        {
            Id = slide.Id,
            Title = slide.Title,
            Subtitle = slide.Subtitle,
            ImagePath = slide.ImagePath,
            DisplayOrder = slide.DisplayOrder,
            IsActive = slide.IsActive
        };

        return View("~/Views/Admin/Slides/Edit.cshtml", vm);
    }

    [HttpPost("Edit/{id:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Edit(int id, AdminSlideFormViewModel model, IFormFile? imageFile, CancellationToken ct)
    {
        var slide = await _db.HomeSlides.FirstOrDefaultAsync(s => s.Id == id, ct);
        if (slide is null)
        {
            return NotFound();
        }

        model.Id = id;
        model.Title = model.Title?.Trim() ?? string.Empty;
        if (string.IsNullOrWhiteSpace(model.Title))
        {
            ModelState.AddModelError(nameof(model.Title), "Vui lòng nhập tiêu đề slide.");
        }

        if (!ModelState.IsValid)
        {
            if (string.IsNullOrWhiteSpace(model.ImagePath))
            {
                model.ImagePath = slide.ImagePath;
            }
            return View("~/Views/Admin/Slides/Edit.cshtml", model);
        }

        var oldImagePath = slide.ImagePath;
        string? uploadedPath = null;
        string newImagePath;

        var hasUploadedFile = imageFile is not null && (imageFile.Length > 0 || !string.IsNullOrWhiteSpace(imageFile.FileName));
        if (hasUploadedFile)
        {
            try
            {
                uploadedPath = await _fileStorage.SaveImageAsync(imageFile!, "slides", ct);
                newImagePath = uploadedPath;
            }
            catch (ArgumentException ex)
            {
                ModelState.AddModelError(nameof(model.ImagePath), ex.Message);
                model.ImagePath = oldImagePath;
                return View("~/Views/Admin/Slides/Edit.cshtml", model);
            }
        }
        else if (!Request.Form.ContainsKey(nameof(model.ImagePath)))
        {
            newImagePath = oldImagePath;
        }
        else
        {
            var url = model.ImagePath?.Trim();
            if (string.IsNullOrWhiteSpace(url))
            {
                ModelState.AddModelError(nameof(model.ImagePath), "Vui lòng tải lên tệp ảnh hoặc nhập đường dẫn ảnh hợp lệ.");
                return View("~/Views/Admin/Slides/Edit.cshtml", model);
            }

            if (!_sanitizer.IsSafeUrl(url))
            {
                ModelState.AddModelError(nameof(model.ImagePath), "Đường dẫn ảnh không hợp lệ hoặc không an toàn.");
                return View("~/Views/Admin/Slides/Edit.cshtml", model);
            }

            newImagePath = url;
        }

        slide.Title = model.Title;
        slide.Subtitle = string.IsNullOrWhiteSpace(model.Subtitle) ? null : model.Subtitle.Trim();
        slide.ImagePath = newImagePath;
        slide.DisplayOrder = model.DisplayOrder;
        slide.IsActive = model.IsActive;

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
            _logger.LogError(ex, "Failed to update HomeSlide {SlideId}", id);
            throw;
        }

        if (!string.Equals(oldImagePath, newImagePath, StringComparison.OrdinalIgnoreCase))
        {
            _fileStorage.DeleteUploadedFileIfLocal(oldImagePath);
        }

        TempData["SuccessMessage"] = "Đã cập nhật slide.";
        return RedirectToAction(nameof(Index));
    }

    [HttpPost("Delete/{id:int}")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Delete(int id, CancellationToken ct)
    {
        var slide = await _db.HomeSlides.FirstOrDefaultAsync(s => s.Id == id, ct);
        if (slide is null)
        {
            return NotFound();
        }

        var oldImagePath = slide.ImagePath;
        _db.HomeSlides.Remove(slide);
        await _db.SaveChangesAsync(ct);

        _fileStorage.DeleteUploadedFileIfLocal(oldImagePath);

        TempData["SuccessMessage"] = "Đã xóa slide.";
        return RedirectToAction(nameof(Index));
    }
}
