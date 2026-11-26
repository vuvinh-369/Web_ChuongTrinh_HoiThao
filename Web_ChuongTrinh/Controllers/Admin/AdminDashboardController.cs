using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;
using Web_ChuongTrinh.Models.ViewModels.Admin;

namespace Web_ChuongTrinh.Controllers.Admin;

[Authorize(Roles = "Admin")]
[Route("Admin")]
public class AdminDashboardController : Controller
{
    private readonly AppDbContext _db;

    public AdminDashboardController(AppDbContext db)
    {
        _db = db;
    }

    [HttpGet("")]
    public async Task<IActionResult> Index(CancellationToken ct)
    {
        var totalSlides = await _db.HomeSlides.AsNoTracking().CountAsync(ct);
        var activeSlides = await _db.HomeSlides.AsNoTracking().CountAsync(s => s.IsActive, ct);
        var totalButtons = await _db.HubButtons.AsNoTracking().CountAsync(ct);
        var activeButtons = await _db.HubButtons.AsNoTracking().CountAsync(b => b.IsActive, ct);
        var totalPages = await _db.DynamicPages.AsNoTracking().CountAsync(ct);
        var activePages = await _db.DynamicPages.AsNoTracking().CountAsync(p => p.IsActive && p.HubButton.IsActive, ct);
        var totalBlocks = await _db.PageBlocks.AsNoTracking().CountAsync(ct);

        var recentPages = await _db.DynamicPages
            .AsNoTracking()
            .OrderByDescending(p => p.UpdatedAt)
            .ThenByDescending(p => p.Id)
            .Take(8)
            .Select(p => new AdminDashboardPageSummaryViewModel
            {
                PageId = p.Id,
                Title = p.Title,
                Slug = p.Slug,
                ButtonLabel = p.HubButton.Label,
                IsActive = p.IsActive && p.HubButton.IsActive,
                BlockCount = p.Blocks.Count,
                UpdatedAt = p.UpdatedAt
            })
            .ToListAsync(ct);

        var vm = new AdminDashboardViewModel
        {
            TotalSlides = totalSlides,
            ActiveSlides = activeSlides,
            TotalButtons = totalButtons,
            ActiveButtons = activeButtons,
            TotalPages = totalPages,
            ActivePages = activePages,
            TotalBlocks = totalBlocks,
            RecentPages = recentPages
        };

        return View("~/Views/Admin/Dashboard/Index.cshtml", vm);
    }
}
