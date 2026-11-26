namespace Web_ChuongTrinh.Services;

public interface IContentSanitizerService
{
    string SanitizeRichHtml(string? rawHtml);
    string? ExtractYouTubeEmbedUrl(string? url);
    bool IsSafeUrl(string? url);
}
