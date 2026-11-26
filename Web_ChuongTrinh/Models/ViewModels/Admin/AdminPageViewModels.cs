using System.ComponentModel.DataAnnotations;
using Web_ChuongTrinh.Models.Entities;

namespace Web_ChuongTrinh.Models.ViewModels.Admin;

public class AdminPageEditViewModel
{
    public int PageId { get; set; }
    public int HubButtonId { get; set; }
    public string ButtonLabel { get; set; } = string.Empty;
    public string Slug { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string? Description { get; set; }
    public bool IsActive { get; set; }
    public DateTime UpdatedAt { get; set; }
    public IReadOnlyList<AdminBlockItemViewModel> Blocks { get; set; } = [];
    public int SuggestedNextOrder => Blocks.Count > 0 ? Blocks.Max(b => b.DisplayOrder) + 1 : 1;
}

public class AdminPageMetaInputModel
{
    [Required(ErrorMessage = "Vui lòng nhập tiêu đề trang.")]
    [StringLength(200, ErrorMessage = "Tiêu đề tối đa 200 ký tự.")]
    public string Title { get; set; } = string.Empty;

    [StringLength(500, ErrorMessage = "Mô tả tối đa 500 ký tự.")]
    public string? Description { get; set; }

    public bool IsActive { get; set; } = true;
}

public class AdminBlockItemViewModel
{
    public int Id { get; set; }
    public BlockType BlockType { get; set; }
    public string? Title { get; set; }
    public string? Content { get; set; }
    public string? MediaUrl { get; set; }
    public string? LinkUrl { get; set; }
    public string? LinkLabel { get; set; }
    public int DisplayOrder { get; set; }
    public bool IsActive { get; set; }
}

public class AdminBlockFormViewModel
{
    public BlockType BlockType { get; set; } = BlockType.HeadingText;

    [StringLength(250, ErrorMessage = "Tiêu đề khối tối đa 250 ký tự.")]
    public string? Title { get; set; }

    public string? Content { get; set; }

    [StringLength(500, ErrorMessage = "Đường dẫn media tối đa 500 ký tự.")]
    public string? MediaUrl { get; set; }

    [StringLength(500, ErrorMessage = "Đường dẫn liên kết tối đa 500 ký tự.")]
    public string? LinkUrl { get; set; }

    [StringLength(150, ErrorMessage = "Nhãn liên kết tối đa 150 ký tự.")]
    public string? LinkLabel { get; set; }

    public int DisplayOrder { get; set; } = 1;

    public bool IsActive { get; set; } = true;
}
