using System.Globalization;
using System.Text;
using Microsoft.EntityFrameworkCore;
using Web_ChuongTrinh.Data;

namespace Web_ChuongTrinh.Services;

public sealed class SlugService : ISlugService
{
    private const int MaxSlugLength = 160;
    private const int PrefixLookupLength = 140;
    private const string FallbackSlug = "trang";

    private readonly AppDbContext _db;

    public SlugService(AppDbContext db)
    {
        _db = db;
    }

    public async Task<string> GenerateUniquePageSlugAsync(
        string title,
        int? excludePageId = null,
        CancellationToken ct = default)
    {
        var baseSlug = NormalizeSlug(title);
        var searchPrefix = baseSlug.Length > PrefixLookupLength
            ? baseSlug[..PrefixLookupLength]
            : baseSlug;

        var existingSlugs = await _db.DynamicPages
            .AsNoTracking()
            .Where(p => !excludePageId.HasValue || p.Id != excludePageId.Value)
            .Where(p => p.Slug == baseSlug || p.Slug.StartsWith(searchPrefix))
            .Select(p => p.Slug)
            .ToListAsync(ct);

        var taken = new HashSet<string>(existingSlugs, StringComparer.OrdinalIgnoreCase);

        if (!taken.Contains(baseSlug))
        {
            return baseSlug;
        }

        for (var suffix = 2; ; suffix++)
        {
            var suffixText = $"-{suffix}";
            var maxBaseLength = MaxSlugLength - suffixText.Length;
            var trimmedBase = (baseSlug.Length > maxBaseLength
                ? baseSlug[..maxBaseLength]
                : baseSlug).TrimEnd('-');

            if (string.IsNullOrEmpty(trimmedBase))
            {
                trimmedBase = FallbackSlug;
                if (trimmedBase.Length > maxBaseLength)
                {
                    trimmedBase = trimmedBase[..maxBaseLength];
                }
            }

            var candidate = $"{trimmedBase}{suffixText}";
            if (!taken.Contains(candidate))
            {
                return candidate;
            }
        }
    }

    private static string NormalizeSlug(string? title)
    {
        if (string.IsNullOrWhiteSpace(title))
        {
            return FallbackSlug;
        }

        var normalized = title
            .Replace('đ', 'd')
            .Replace('Đ', 'd')
            .ToLowerInvariant()
            .Normalize(NormalizationForm.FormD);

        var sb = new StringBuilder(normalized.Length);
        var pendingDash = false;

        foreach (var ch in normalized)
        {
            if (CharUnicodeInfo.GetUnicodeCategory(ch) == UnicodeCategory.NonSpacingMark)
            {
                continue;
            }

            if (ch is (>= 'a' and <= 'z') or (>= '0' and <= '9'))
            {
                if (pendingDash && sb.Length > 0)
                {
                    sb.Append('-');
                }

                sb.Append(ch);
                pendingDash = false;
            }
            else
            {
                pendingDash = true;
            }
        }

        var result = sb.ToString().Trim('-');
        if (string.IsNullOrEmpty(result))
        {
            return FallbackSlug;
        }

        if (result.Length > MaxSlugLength)
        {
            result = result[..MaxSlugLength].TrimEnd('-');
            if (string.IsNullOrEmpty(result))
            {
                return FallbackSlug;
            }
        }

        return result;
    }
}
