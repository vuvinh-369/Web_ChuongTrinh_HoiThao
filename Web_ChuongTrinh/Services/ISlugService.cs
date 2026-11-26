namespace Web_ChuongTrinh.Services;

public interface ISlugService
{
    Task<string> GenerateUniquePageSlugAsync(
        string title,
        int? excludePageId = null,
        CancellationToken ct = default);
}
