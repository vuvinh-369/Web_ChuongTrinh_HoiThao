using System.ComponentModel.DataAnnotations;

namespace Web_ChuongTrinh.Models.Entities
{
    public class PageBlock
    {
        public int Id { get; set; }

        public int DynamicPageId { get; set; }

        public BlockType BlockType { get; set; }

        [MaxLength(250)]
        public string? Title { get; set; }

        public string? Content { get; set; }

        [MaxLength(500)]
        public string? MediaUrl { get; set; }

        [MaxLength(500)]
        public string? LinkUrl { get; set; }

        [MaxLength(150)]
        public string? LinkLabel { get; set; }

        public int DisplayOrder { get; set; }

        public bool IsActive { get; set; } = true;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DynamicPage DynamicPage { get; set; } = null!;
    }
}
