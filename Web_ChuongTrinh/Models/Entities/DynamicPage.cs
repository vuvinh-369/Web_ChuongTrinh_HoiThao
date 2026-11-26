using System.ComponentModel.DataAnnotations;

namespace Web_ChuongTrinh.Models.Entities
{
    public class DynamicPage
    {
        public int Id { get; set; }

        public int HubButtonId { get; set; }

        [Required, MaxLength(200)]
        public string Title { get; set; } = string.Empty;

        [Required, MaxLength(160)]
        public string Slug { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? Description { get; set; }

        public bool IsActive { get; set; } = true;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        public HubButton HubButton { get; set; } = null!;

        public ICollection<PageBlock> Blocks { get; set; } = new List<PageBlock>();
    }
}
