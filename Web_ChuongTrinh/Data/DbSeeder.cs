using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Models.Entities;

namespace Web_ChuongTrinh.Data
{
    public static class DbSeeder
    {
        public static async Task SeedAsync(AppDbContext db, CancellationToken ct = default)
        {
            var strategy = db.Database.CreateExecutionStrategy();
            await strategy.ExecuteAsync(async () =>
            {
                await using var transaction = await db.Database.BeginTransactionAsync(ct);

                var now = DateTime.UtcNow;

                if (!await db.AdminUsers.AnyAsync(u => u.Username == "admin", ct))
                {
                    var hasher = new PasswordHasher<AdminUser>();
                    var admin = new AdminUser
                    {
                        Username = "admin",
                        DisplayName = "Quản trị viên VKIT",
                        Role = "Admin",
                        IsActive = true,
                        CreatedAt = now
                    };
                    admin.PasswordHash = hasher.HashPassword(admin, "Admin@123456");
                    db.AdminUsers.Add(admin);
                    await db.SaveChangesAsync(ct);
                }

                if (!await db.HomeSlides.AnyAsync(ct))
                {
                    db.HomeSlides.AddRange(
                        new HomeSlide
                        {
                            Title = "VKIT 2025 - 2026",
                            Subtitle = "Chương trình trình chiếu & kết nối đổi mới sáng tạo",
                            ImagePath = "/images/seed/slide-vkit-2025-2026.svg",
                            DisplayOrder = 1,
                            IsActive = true,
                            CreatedAt = now
                        },
                        new HomeSlide
                        {
                            Title = "Lộ Trình Chương Trình 2025 - 2026",
                            Subtitle = "Bốn cột mốc chiến lược xuyên suốt năm hoạt động",
                            ImagePath = "/images/seed/slide-timeline-overview.svg",
                            DisplayOrder = 2,
                            IsActive = true,
                            CreatedAt = now
                        },
                        new HomeSlide
                        {
                            Title = "Vinh Danh & Hoạt Động Tiêu Biểu",
                            Subtitle = "Tôn vinh các sáng kiến công nghệ và tập thể dẫn đầu",
                            ImagePath = "/images/seed/slide-vinh-danh-tieu-bieu.svg",
                            DisplayOrder = 3,
                            IsActive = true,
                            CreatedAt = now
                        }
                    );
                    await db.SaveChangesAsync(ct);
                }

                if (!await db.HubButtons.AnyAsync(ct) && !await db.DynamicPages.AnyAsync(ct))
                {
                    var buttons = new List<HubButton>
                    {
                        new HubButton
                        {
                            Label = "TIMELINE CHƯƠNG TRÌNH",
                            Subtitle = "Lộ trình sự kiện trọng tâm 2025 - 2026",
                            BadgeText = "01",
                            StyleVariant = "cyan-blue",
                            DisplayOrder = 1,
                            IsActive = true,
                            CreatedAt = now,
                            DynamicPage = new DynamicPage
                            {
                                Title = "Timeline Chương Trình VKIT 2025 - 2026",
                                Slug = "timeline-chuong-trinh",
                                Description = "Toàn cảnh các giai đoạn triển khai, sự kiện và cột mốc quan trọng của chương trình VKIT 2025 - 2026.",
                                IsActive = true,
                                CreatedAt = now,
                                UpdatedAt = now,
                                Blocks = new List<PageBlock>
                                {
                                    new PageBlock
                                    {
                                        BlockType = BlockType.HeadingText,
                                        Title = "Lộ Trình Triển Khai Toàn Chương Trình",
                                        Content = "Chương trình VKIT 2025 - 2026 gồm 4 giai đoạn chiến lược từ Khởi động, Tăng tốc sáng tạo đến Thẩm định & Vinh danh và Gala Tổng kết.",
                                        DisplayOrder = 1,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.Image,
                                        Title = "Sơ Đồ Cột Mốc VKIT 2025 - 2026",
                                        Content = "Các mốc thời gian chính xuyên suốt bốn quý hoạt động.",
                                        MediaUrl = "/images/seed/block-timeline-roadmap.svg",
                                        DisplayOrder = 2,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.VideoLink,
                                        Title = "Video Giới Thiệu Chương Trình VKIT",
                                        Content = "Tổng quan tầm nhìn, sứ mệnh và lộ trình các hoạt động nổi bật 2025 - 2026.",
                                        MediaUrl = "/images/seed/slide-vkit-2025-2026.svg",
                                        LinkUrl = "https://www.youtube.com/watch?v=vkit2025program",
                                        LinkLabel = "Xem video giới thiệu",
                                        DisplayOrder = 3,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.FreeformHtml,
                                        Title = "Chi Tiết Các Mốc Thời Gian",
                                        Content = "<div class='vkit-timeline-grid'><ul><li><strong>Q1/2025:</strong> Lễ phát động &amp; Công bố thể lệ chương trình</li><li><strong>Q2–Q3/2025:</strong> Chuỗi workshop chuyên đề &amp; Thử thách sáng tạo</li><li><strong>Q4/2025:</strong> Thẩm định hồ sơ &amp; Bình chọn các hạng mục</li><li><strong>Q1/2026:</strong> Gala Tổng kết &amp; Trao giải VKIT</li></ul></div>",
                                        DisplayOrder = 4,
                                        IsActive = true,
                                        CreatedAt = now
                                    }
                                }
                            }
                        },
                        new HubButton
                        {
                            Label = "HẠNG MỤC VINH DANH",
                            Subtitle = "Tôn vinh tập thể và cá nhân xuất sắc",
                            BadgeText = "02",
                            StyleVariant = "blue-purple",
                            DisplayOrder = 2,
                            IsActive = true,
                            CreatedAt = now,
                            DynamicPage = new DynamicPage
                            {
                                Title = "Hạng Mục Vinh Danh VKIT 2025 - 2026",
                                Slug = "hang-muc-vinh-danh",
                                Description = "Các giải thưởng chính thức tôn vinh sáng kiến công nghệ, tập thể dẫn đầu và gương mặt truyền cảm hứng.",
                                IsActive = true,
                                CreatedAt = now,
                                UpdatedAt = now,
                                Blocks = new List<PageBlock>
                                {
                                    new PageBlock
                                    {
                                        BlockType = BlockType.HeadingText,
                                        Title = "Cơ Cấu Giải Thưởng & Tiêu Chí Xét Chọn",
                                        Content = "Tôn vinh những đóng góp nổi bật về công nghệ, vận hành hiệu quả và tinh thần phụng sự cộng đồng VKIT.",
                                        DisplayOrder = 1,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.Image,
                                        Title = "Bảng Vinh Danh Các Hạng Mục",
                                        Content = "Ba nhóm giải thưởng trọng tâm mùa giải 2025 - 2026.",
                                        MediaUrl = "/images/seed/block-vinh-danh-cup.svg",
                                        DisplayOrder = 2,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.FreeformHtml,
                                        Title = "Danh Sách Hạng Mục Chính Thức",
                                        Content = "<div class='vkit-awards'><ul><li><strong>Sáng Kiến Công Nghệ Xuất Sắc:</strong> Giải pháp chuyển đổi số ứng dụng thực tiễn cao.</li><li><strong>Tập Thể Dẫn Đầu Kết Nối:</strong> Đơn vị có phong trào hoạt động sôi nổi và lan tỏa nhất.</li><li><strong>Gương Mặt Truyền Cảm Hứng:</strong> Cá nhân tiêu biểu đồng hành và đóng góp bền bỉ cho VKIT.</li></ul></div>",
                                        DisplayOrder = 3,
                                        IsActive = true,
                                        CreatedAt = now
                                    }
                                }
                            }
                        },
                        new HubButton
                        {
                            Label = "HOẠT ĐỘNG TIÊU BIỂU 2025 - 2026",
                            Subtitle = "Điểm nhấn sự kiện, hội thảo và cộng đồng",
                            BadgeText = "03",
                            StyleVariant = "green",
                            DisplayOrder = 3,
                            IsActive = true,
                            CreatedAt = now,
                            DynamicPage = new DynamicPage
                            {
                                Title = "Hoạt Động Tiêu Biểu 2025 - 2026",
                                Slug = "hoat-dong-tieu-bieu-2025-2026",
                                Description = "Tổng hợp những dấu ấn hội thảo, cuộc thi sáng tạo và dự án cộng đồng nổi bật của VKIT.",
                                IsActive = true,
                                CreatedAt = now,
                                UpdatedAt = now,
                                Blocks = new List<PageBlock>
                                {
                                    new PageBlock
                                    {
                                        BlockType = BlockType.HeadingText,
                                        Title = "Chuỗi Sự Kiện Nổi Bật Nhiệm Kỳ 2025 - 2026",
                                        Content = "Ghi nhận những dấu ấn hợp tác, hội thảo chuyên sâu và dự án cộng đồng xuyên suốt năm 2025 - 2026.",
                                        DisplayOrder = 1,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.Image,
                                        Title = "Toàn Cảnh Hoạt Động VKIT",
                                        Content = "Hội thảo công nghệ, cuộc thi sáng tạo và kết nối cộng đồng.",
                                        MediaUrl = "/images/seed/block-hoat-dong-gallery.svg",
                                        DisplayOrder = 2,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.VideoLink,
                                        Title = "Phóng Sự Hoạt Động Tiêu Biểu",
                                        Content = "Nhìn lại những khoảnh khắc ấn tượng cùng đội ngũ thực hiện chương trình.",
                                        MediaUrl = "/images/seed/slide-vinh-danh-tieu-bieu.svg",
                                        LinkUrl = "https://www.youtube.com/watch?v=vkit2025highlights",
                                        LinkLabel = "Mở liên kết phóng sự",
                                        DisplayOrder = 3,
                                        IsActive = true,
                                        CreatedAt = now
                                    },
                                    new PageBlock
                                    {
                                        BlockType = BlockType.FreeformHtml,
                                        Title = "Thống Kê Nổi Bật",
                                        Content = "<p>Hơn <strong>12 chương trình chuyên đề</strong>, <strong>30+ sáng kiến</strong> và sự đồng hành của toàn thể thành viên VKIT trong giai đoạn 2025 - 2026.</p>",
                                        DisplayOrder = 4,
                                        IsActive = true,
                                        CreatedAt = now
                                    }
                                }
                            }
                        }
                    };

                    db.HubButtons.AddRange(buttons);
                    await db.SaveChangesAsync(ct);
                }

                await transaction.CommitAsync(ct);
            });
        }
    }
}
