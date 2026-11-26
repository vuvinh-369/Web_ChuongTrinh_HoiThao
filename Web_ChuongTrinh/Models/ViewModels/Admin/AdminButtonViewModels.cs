using System.ComponentModel.DataAnnotations;

namespace Web_ChuongTrinh.Models.ViewModels.Admin;

public class AdminButtonListItemViewModel
{
    public int Id { get; set; }
    public string Label { get; set; } = string.Empty;
    public string? Subtitle { get; set; }
    public string? BadgeText { get; set; }
    public string StyleVariant { get; set; } = "cyan-blue";
    public int DisplayOrder { get; set; }
    public bool IsActive { get; set; }
    public int? PageId { get; set; }
    public string? PageSlug { get; set; }
    public string? PageTitle { get; set; }
    public int BlockCount { get; set; }
}

public class AdminButtonFormViewModel
{
    public int Id { get; set; }

    [Required(ErrorMessage = "Vui lòng nhập nhãn nút.")]
    [StringLength(150, ErrorMessage = "Nhãn nút tối đa 150 ký tự.")]
    public string Label { get; set; } = string.Empty;

    [StringLength(300, ErrorMessage = "Mô tả phụ tối đa 300 ký tự.")]
    public string? Subtitle { get; set; }

    [StringLength(20, ErrorMessage = "Nhãn huy hiệu tối đa 20 ký tự.")]
    public string? BadgeText { get; set; }

    [StringLength(32, ErrorMessage = "Kiểu hiển thị tối đa 32 ký tự.")]
    public string StyleVariant { get; set; } = "cyan-blue";

    public int DisplayOrder { get; set; } = 1;

    public bool IsActive { get; set; } = true;

    public int? PageId { get; set; }
    public string? PageSlug { get; set; }
}
