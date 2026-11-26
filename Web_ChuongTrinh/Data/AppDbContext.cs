using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Models.Entities;

namespace Web_ChuongTrinh.Data
{
    public class AppDbContext : DbContext
    {
        public AppDbContext(DbContextOptions<AppDbContext> options)
            : base(options)
        {
        }

        public DbSet<AdminUser> AdminUsers => Set<AdminUser>();
        public DbSet<HomeSlide> HomeSlides => Set<HomeSlide>();
        public DbSet<HubButton> HubButtons => Set<HubButton>();
        public DbSet<DynamicPage> DynamicPages => Set<DynamicPage>();
        public DbSet<PageBlock> PageBlocks => Set<PageBlock>();

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            modelBuilder.Entity<AdminUser>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.Username).IsUnique();
                entity.Property(e => e.Username).HasMaxLength(64).IsRequired();
                entity.Property(e => e.PasswordHash).HasMaxLength(512).IsRequired();
                entity.Property(e => e.DisplayName).HasMaxLength(128).IsRequired();
                entity.Property(e => e.Role).HasMaxLength(32).IsRequired().HasDefaultValue("Admin");
                entity.Property(e => e.IsActive).HasDefaultValue(true);
                entity.Property(e => e.CreatedAt).HasColumnType("datetime2");
            });

            modelBuilder.Entity<HomeSlide>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Title).HasMaxLength(200).IsRequired();
                entity.Property(e => e.Subtitle).HasMaxLength(500);
                entity.Property(e => e.ImagePath).HasMaxLength(500).IsRequired();
                entity.Property(e => e.IsActive).HasDefaultValue(true);
                entity.Property(e => e.CreatedAt).HasColumnType("datetime2");
                entity.HasIndex(e => new { e.IsActive, e.DisplayOrder });
            });

            modelBuilder.Entity<HubButton>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.Property(e => e.Label).HasMaxLength(150).IsRequired();
                entity.Property(e => e.Subtitle).HasMaxLength(300);
                entity.Property(e => e.BadgeText).HasMaxLength(20);
                entity.Property(e => e.StyleVariant).HasMaxLength(32).IsRequired().HasDefaultValue("cyan-blue");
                entity.Property(e => e.IsActive).HasDefaultValue(true);
                entity.Property(e => e.CreatedAt).HasColumnType("datetime2");
                entity.HasIndex(e => new { e.IsActive, e.DisplayOrder });

                entity.HasOne(b => b.DynamicPage)
                      .WithOne(p => p.HubButton)
                      .HasForeignKey<DynamicPage>(p => p.HubButtonId)
                      .OnDelete(DeleteBehavior.Cascade);
            });

            modelBuilder.Entity<DynamicPage>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.HubButtonId).IsUnique();
                entity.HasIndex(e => e.Slug).IsUnique();
                entity.Property(e => e.Title).HasMaxLength(200).IsRequired();
                entity.Property(e => e.Slug).HasMaxLength(160).IsRequired();
                entity.Property(e => e.Description).HasMaxLength(500);
                entity.Property(e => e.IsActive).HasDefaultValue(true);
                entity.Property(e => e.CreatedAt).HasColumnType("datetime2");
                entity.Property(e => e.UpdatedAt).HasColumnType("datetime2");

                entity.HasMany(p => p.Blocks)
                      .WithOne(b => b.DynamicPage)
                      .HasForeignKey(b => b.DynamicPageId)
                      .OnDelete(DeleteBehavior.Cascade);
            });

            modelBuilder.Entity<PageBlock>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.Property(e => e.BlockType).HasConversion<int>().IsRequired();
                entity.Property(e => e.Title).HasMaxLength(250);
                entity.Property(e => e.Content).HasColumnType("nvarchar(max)");
                entity.Property(e => e.MediaUrl).HasMaxLength(500);
                entity.Property(e => e.LinkUrl).HasMaxLength(500);
                entity.Property(e => e.LinkLabel).HasMaxLength(150);
                entity.Property(e => e.IsActive).HasDefaultValue(true);
                entity.Property(e => e.CreatedAt).HasColumnType("datetime2");
                entity.HasIndex(e => new { e.DynamicPageId, e.IsActive, e.DisplayOrder });
            });
        }
    }
}
