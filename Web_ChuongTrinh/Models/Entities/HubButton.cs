using System.ComponentModel.DataAnnotations;

namespace Web_ChuongTrinh.Models.Entities
{
    public class HubButton
    {
        public int Id { get; set; }

        [Required, MaxLength(150)]
        public string Label { get; set; } = string.Empty;

        [MaxLength(300)]
        public string? Subtitle { get; set; }

        [MaxLength(20)]
        public string? BadgeText { get; set; }

        [Required, MaxLength(32)]
        public string StyleVariant { get; set; } = "cyan-blue";

        public int DisplayOrder { get; set; }

        public bool IsActive { get; set; } = true;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DynamicPage? DynamicPage { get; set; }
    }
}
