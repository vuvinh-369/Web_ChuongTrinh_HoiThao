using Web_ChuongTrinh.Models.Entities;

namespace Web_ChuongTrinh.Models.ViewModels
{
    public class ShowcaseHomeViewModel
    {
        public IReadOnlyList<ShowcaseSlideItemViewModel> Slides { get; init; } = [];
    }

    public class ShowcaseSlideItemViewModel
    {
        public int Id { get; init; }
        public string Title { get; init; } = string.Empty;
        public string? Subtitle { get; init; }
        public string ImagePath { get; init; } = string.Empty;
        public int DisplayOrder { get; init; }
    }

    public class ShowcaseHubViewModel
    {
        public IReadOnlyList<ShowcaseHubButtonViewModel> Buttons { get; init; } = [];
    }

    public class ShowcaseHubButtonViewModel
    {
        public int Id { get; init; }
        public string Label { get; init; } = string.Empty;
        public string? Subtitle { get; init; }
        public string? BadgeText { get; init; }
        public string StyleVariant { get; init; } = "cyan-blue";
        public int DisplayOrder { get; init; }
        public string Slug { get; init; } = string.Empty;

        public string VariantCssClass => StyleVariant?.Trim().ToLowerInvariant() switch
        {
            "cyan-blue" => "hub-pill--cyan-blue",
            "blue-purple" => "hub-pill--blue-purple",
            "green" => "hub-pill--green",
            _ => "hub-pill--cyan-blue"
        };
    }

    public class ShowcasePageViewModel
    {
        public int PageId { get; init; }
        public string Title { get; init; } = string.Empty;
        public string Slug { get; init; } = string.Empty;
        public string? Description { get; init; }
        public string ButtonLabel { get; init; } = string.Empty;
        public string ButtonStyleVariant { get; init; } = "cyan-blue";
        public IReadOnlyList<ShowcasePageBlockViewModel> Blocks { get; init; } = [];
    }

    public class ShowcasePageBlockViewModel
    {
        public int Id { get; init; }
        public BlockType BlockType { get; init; }
        public string? Title { get; init; }
        public string? Content { get; init; }
        public string? MediaUrl { get; init; }
        public string? LinkUrl { get; init; }
        public string? LinkLabel { get; init; }
        public int DisplayOrder { get; init; }
        public string SanitizedHtml { get; init; } = string.Empty;
        public string? SafeMediaUrl { get; init; }
        public string? YouTubeEmbedUrl { get; init; }
        public string? SafeLinkUrl { get; init; }
        public string? DirectVideoUrl { get; init; }
        public string? VideoPosterUrl { get; init; }
        public bool IsDirectVideoFile { get; init; }
    }
}
