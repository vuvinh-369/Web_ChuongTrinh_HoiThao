using System.Diagnostics;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;
using Web_ChuongTrinh.Models;
using Web_ChuongTrinh.Models.Entities;
using Web_ChuongTrinh.Models.ViewModels;
using Web_ChuongTrinh.Services;

namespace Web_ChuongTrinh.Controllers
{
    [AllowAnonymous]
    public class HomeController : Controller
    {
        private static readonly string[] DirectVideoExtensions = [".mp4", ".webm", ".ogg", ".m4v"];

        private readonly AppDbContext _db;
        private readonly IContentSanitizerService _sanitizer;

        public HomeController(AppDbContext db, IContentSanitizerService sanitizer)
        {
            _db = db;
            _sanitizer = sanitizer;
        }

        [AcceptVerbs("GET", "HEAD")]
        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public async Task<IActionResult> Index(CancellationToken ct)
        {
            var rawSlides = await _db.HomeSlides
                .AsNoTracking()
                .Where(s => s.IsActive)
                .OrderBy(s => s.DisplayOrder)
                .ThenBy(s => s.Id)
                .Select(s => new
                {
                    s.Id,
                    s.Title,
                    s.Subtitle,
                    s.ImagePath,
                    s.DisplayOrder
                })
                .ToListAsync(ct);

            var slides = rawSlides.Select(s => new ShowcaseSlideItemViewModel
            {
                Id = s.Id,
                Title = s.Title,
                Subtitle = s.Subtitle,
                ImagePath = _sanitizer.IsSafeUrl(s.ImagePath) ? s.ImagePath.Trim() : string.Empty,
                DisplayOrder = s.DisplayOrder
            }).ToList();

            return View(new ShowcaseHomeViewModel
            {
                Slides = slides
            });
        }

        [HttpGet("/hub")]
        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public async Task<IActionResult> Hub(CancellationToken ct)
        {
            var buttons = await _db.HubButtons
                .AsNoTracking()
                .Where(b => b.IsActive && b.DynamicPage != null && b.DynamicPage.IsActive && !string.IsNullOrEmpty(b.DynamicPage.Slug))
                .OrderBy(b => b.DisplayOrder)
                .ThenBy(b => b.Id)
                .Select(b => new ShowcaseHubButtonViewModel
                {
                    Id = b.Id,
                    Label = b.Label,
                    Subtitle = b.Subtitle,
                    BadgeText = b.BadgeText,
                    StyleVariant = b.StyleVariant,
                    DisplayOrder = b.DisplayOrder,
                    Slug = b.DynamicPage!.Slug
                })
                .ToListAsync(ct);

            return View(new ShowcaseHubViewModel
            {
                Buttons = buttons
            });
        }

        [HttpGet("/page/{slug?}")]
        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public async Task<IActionResult> Page(string? slug, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(slug))
            {
                return NotFoundPage();
            }

            var normalizedSlug = slug.Trim();
            if (normalizedSlug.Contains("..", StringComparison.Ordinal)
                || normalizedSlug.Contains('/')
                || normalizedSlug.Contains('\\'))
            {
                return NotFoundPage();
            }

            var pageData = await _db.DynamicPages
                .AsNoTracking()
                .Where(p => p.Slug == normalizedSlug && p.IsActive && p.HubButton.IsActive)
                .Select(p => new
                {
                    p.Id,
                    p.Title,
                    p.Slug,
                    p.Description,
                    ButtonLabel = p.HubButton.Label,
                    ButtonStyleVariant = p.HubButton.StyleVariant,
                    Blocks = p.Blocks
                        .Where(b => b.IsActive)
                        .OrderBy(b => b.DisplayOrder)
                        .ThenBy(b => b.Id)
                        .Select(b => new
                        {
                            b.Id,
                            b.BlockType,
                            b.Title,
                            b.Content,
                            b.MediaUrl,
                            b.LinkUrl,
                            b.LinkLabel,
                            b.DisplayOrder
                        })
                        .ToList()
                })
                .FirstOrDefaultAsync(ct);

            if (pageData is null)
            {
                return NotFoundPage();
            }

            var blocks = pageData.Blocks.Select(b =>
            {
                var safeMediaUrl = _sanitizer.IsSafeUrl(b.MediaUrl) ? b.MediaUrl!.Trim() : null;
                var safeLinkUrl = _sanitizer.IsSafeUrl(b.LinkUrl) ? b.LinkUrl!.Trim() : null;
                var youTubeEmbedUrl = b.BlockType == BlockType.VideoLink
                    ? _sanitizer.ExtractYouTubeEmbedUrl(b.LinkUrl)
                    : null;
                var mediaIsVideo = b.BlockType == BlockType.VideoLink && IsVideoMediaPath(safeMediaUrl);
                var linkIsVideo = b.BlockType == BlockType.VideoLink && youTubeEmbedUrl is null && IsVideoMediaPath(safeLinkUrl);
                var directVideoUrl = mediaIsVideo ? safeMediaUrl : (linkIsVideo ? safeLinkUrl : null);
                var videoPosterUrl = b.BlockType == BlockType.VideoLink && !mediaIsVideo ? safeMediaUrl : null;

                return new ShowcasePageBlockViewModel
                {
                    Id = b.Id,
                    BlockType = b.BlockType,
                    Title = b.Title,
                    Content = b.Content,
                    MediaUrl = b.MediaUrl,
                    LinkUrl = b.LinkUrl,
                    LinkLabel = b.LinkLabel,
                    DisplayOrder = b.DisplayOrder,
                    SanitizedHtml = b.BlockType == BlockType.FreeformHtml
                        ? _sanitizer.SanitizeRichHtml(b.Content)
                        : string.Empty,
                    SafeMediaUrl = safeMediaUrl,
                    YouTubeEmbedUrl = youTubeEmbedUrl,
                    SafeLinkUrl = safeLinkUrl,
                    DirectVideoUrl = directVideoUrl,
                    VideoPosterUrl = videoPosterUrl,
                    IsDirectVideoFile = directVideoUrl is not null
                };
            }).ToList();

            return View(new ShowcasePageViewModel
            {
                PageId = pageData.Id,
                Title = pageData.Title,
                Slug = pageData.Slug,
                Description = pageData.Description,
                ButtonLabel = pageData.ButtonLabel,
                ButtonStyleVariant = pageData.ButtonStyleVariant,
                Blocks = blocks
            });
        }

        [HttpGet]
        public IActionResult Privacy()
        {
            return View();
        }

        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public IActionResult Error()
        {
            return View(new ErrorViewModel { RequestId = Activity.Current?.Id ?? HttpContext.TraceIdentifier });
        }

        private ContentResult NotFoundPage()
        {
            return new ContentResult
            {
                StatusCode = StatusCodes.Status404NotFound,
                ContentType = "text/html; charset=utf-8",
                Content = """
                    <!DOCTYPE html>
                    <html lang="vi">
                    <head>
                        <meta charset="utf-8" />
                        <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
                        <title>Không tìm thấy nội dung — VKIT</title>
                        <link rel="stylesheet" href="/css/showcase.css" />
                    </head>
                    <body class="showcase-body">
                        <div class="showcase-shell">
                            <main class="showcase-main showcase-main--page" role="main">
                                <div class="page-container">
                                    <section class="empty-showcase-card">
                                        <span class="vkit-kicker">404</span>
                                        <h1 class="empty-showcase-title">Không tìm thấy trang</h1>
                                        <p class="empty-showcase-text">Nội dung bạn tìm kiếm hiện không tồn tại hoặc đã bị ẩn.</p>
                                    </section>
                                </div>
                            </main>
                            <a href="/hub" class="back-circle-btn" aria-label="Quay lại Giao diện 2" title="Quay lại Giao diện 2">&lt;</a>
                        </div>
                    </body>
                    </html>
                    """
            };
        }

        private static bool IsVideoMediaPath(string? url)
        {
            if (string.IsNullOrWhiteSpace(url))
            {
                return false;
            }

            var path = url;
            var queryIndex = path.IndexOfAny(['?', '#']);
            if (queryIndex >= 0)
            {
                path = path[..queryIndex];
            }

            foreach (var ext in DirectVideoExtensions)
            {
                if (path.EndsWith(ext, StringComparison.OrdinalIgnoreCase))
                {
                    return true;
                }
            }

            return false;
        }
    }
}
