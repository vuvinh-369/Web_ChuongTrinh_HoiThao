namespace Web_ChuongTrinh.Models.ViewModels.Admin;

public class AdminDashboardViewModel
{
    public int TotalSlides { get; set; }
    public int ActiveSlides { get; set; }
    public int TotalButtons { get; set; }
    public int ActiveButtons { get; set; }
    public int TotalPages { get; set; }
    public int ActivePages { get; set; }
    public int TotalBlocks { get; set; }
    public IReadOnlyList<AdminDashboardPageSummaryViewModel> RecentPages { get; set; } = [];
}

public class AdminDashboardPageSummaryViewModel
{
    public int PageId { get; set; }
    public string Title { get; set; } = string.Empty;
    public string Slug { get; set; } = string.Empty;
    public string ButtonLabel { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public int BlockCount { get; set; }
    public DateTime UpdatedAt { get; set; }
}
