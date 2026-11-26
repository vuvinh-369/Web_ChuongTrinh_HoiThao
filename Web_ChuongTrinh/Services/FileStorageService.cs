using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace Web_ChuongTrinh.Services;

public sealed class FileStorageService : IFileStorageService
{
    private const long MaxImageBytes = 10L * 1024 * 1024;
    private const long MaxMediaBytes = 50L * 1024 * 1024;

    private static readonly HashSet<string> AllowedSubfolders = new(StringComparer.Ordinal)
    {
        "slides",
        "blocks"
    };

    private static readonly HashSet<string> ImageExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".gif"
    };

    private static readonly HashSet<string> MediaExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".gif",
        ".mp4",
        ".webm"
    };

    private readonly IWebHostEnvironment _env;
    private readonly ILogger<FileStorageService> _logger;

    public FileStorageService(IWebHostEnvironment env, ILogger<FileStorageService> logger)
    {
        _env = env;
        _logger = logger;
    }

    public Task<string> SaveImageAsync(IFormFile file, string subfolder, CancellationToken ct = default)
        => SaveCoreAsync(file, subfolder, ImageExtensions, MaxImageBytes, ct);

    public Task<string> SaveMediaAsync(IFormFile file, string subfolder, CancellationToken ct = default)
        => SaveCoreAsync(file, subfolder, MediaExtensions, MaxMediaBytes, ct);

    public void DeleteUploadedFileIfLocal(string? relativePath)
    {
        if (string.IsNullOrWhiteSpace(relativePath))
        {
            return;
        }

        var trimmed = relativePath.Trim();
        if (!trimmed.StartsWith("/uploads/", StringComparison.OrdinalIgnoreCase))
        {
            return;
        }

        if (trimmed.Contains('\\') || trimmed.Contains('\0') || trimmed.Contains('?') || trimmed.Contains('#'))
        {
            return;
        }

        var relativeSegment = trimmed["/uploads/".Length..].TrimStart('/');
        if (string.IsNullOrWhiteSpace(relativeSegment) || relativeSegment.EndsWith('/'))
        {
            return;
        }

        var uploadsRoot = GetUploadsRoot();
        var canonicalRoot = Path.GetFullPath(uploadsRoot)
            .TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar)
            + Path.DirectorySeparatorChar;

        var candidate = Path.Combine(uploadsRoot, relativeSegment.Replace('/', Path.DirectorySeparatorChar));
        var canonicalTarget = Path.GetFullPath(candidate);

        if (!canonicalTarget.StartsWith(canonicalRoot, StringComparison.OrdinalIgnoreCase))
        {
            return;
        }

        if (Path.GetFileName(canonicalTarget).Equals(".gitkeep", StringComparison.OrdinalIgnoreCase))
        {
            return;
        }

        try
        {
            if (File.Exists(canonicalTarget))
            {
                File.Delete(canonicalTarget);
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            _logger.LogWarning(ex, "Could not delete uploaded file at {Path}", canonicalTarget);
        }
    }

    private async Task<string> SaveCoreAsync(
        IFormFile file,
        string subfolder,
        HashSet<string> allowedExtensions,
        long maxBytes,
        CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(file);

        if (file.Length <= 0)
        {
            throw new ArgumentException("Tệp tải lên không được rỗng.", nameof(file));
        }

        if (file.Length > maxBytes)
        {
            throw new ArgumentException($"Kích thước tệp vượt quá giới hạn cho phép ({maxBytes / (1024 * 1024)} MB).", nameof(file));
        }

        var ext = Path.GetExtension(file.FileName)?.ToLowerInvariant();
        if (string.IsNullOrEmpty(ext) || !allowedExtensions.Contains(ext))
        {
            throw new ArgumentException("Định dạng tệp không được hỗ trợ.", nameof(file));
        }

        var safeSubfolder = SanitizeSubfolder(subfolder);

        await using var input = file.OpenReadStream();
        var header = new byte[12];
        var bytesRead = 0;
        while (bytesRead < header.Length)
        {
            var read = await input.ReadAsync(header.AsMemory(bytesRead, header.Length - bytesRead), ct);
            if (read == 0)
            {
                break;
            }
            bytesRead += read;
        }

        if (!HasValidMagicBytes(ext, header.AsSpan(0, bytesRead)))
        {
            throw new ArgumentException("Nội dung tệp không khớp với định dạng mở rộng.", nameof(file));
        }

        var targetDir = Path.Combine(GetUploadsRoot(), safeSubfolder);
        Directory.CreateDirectory(targetDir);

        var fileName = $"{Guid.NewGuid():N}{ext}";
        var fullPath = Path.Combine(targetDir, fileName);

        try
        {
            await using var output = new FileStream(
                fullPath,
                FileMode.CreateNew,
                FileAccess.Write,
                FileShare.None,
                bufferSize: 81920,
                useAsync: true);

            await output.WriteAsync(header.AsMemory(0, bytesRead), ct);

            long totalWritten = bytesRead;
            var buffer = new byte[81920];
            while (true)
            {
                var read = await input.ReadAsync(buffer, ct);
                if (read == 0)
                {
                    break;
                }

                totalWritten += read;
                if (totalWritten > maxBytes)
                {
                    throw new ArgumentException($"Kích thước tệp vượt quá giới hạn cho phép ({maxBytes / (1024 * 1024)} MB).", nameof(file));
                }

                await output.WriteAsync(buffer.AsMemory(0, read), ct);
            }

            await output.FlushAsync(ct);
        }
        catch
        {
            try
            {
                if (File.Exists(fullPath))
                {
                    File.Delete(fullPath);
                }
            }
            catch (Exception cleanupEx)
            {
                _logger.LogWarning(cleanupEx, "Failed to clean up partial upload at {Path}", fullPath);
            }

            throw;
        }

        return $"/uploads/{safeSubfolder}/{fileName}";
    }

    private string GetUploadsRoot()
    {
        var webRoot = _env.WebRootPath ?? Path.Combine(_env.ContentRootPath, "wwwroot");
        return Path.Combine(webRoot, "uploads");
    }

    private static string SanitizeSubfolder(string subfolder)
    {
        if (string.IsNullOrWhiteSpace(subfolder)
            || subfolder.Contains('/')
            || subfolder.Contains('\\')
            || subfolder.Contains("..", StringComparison.Ordinal)
            || subfolder.Contains(':')
            || subfolder.Contains('\0'))
        {
            throw new ArgumentException("Thư mục lưu trữ không hợp lệ.", nameof(subfolder));
        }

        var normalized = subfolder.Trim().ToLowerInvariant();
        if (!AllowedSubfolders.Contains(normalized))
        {
            throw new ArgumentException("Thư mục lưu trữ không được phép.", nameof(subfolder));
        }

        return normalized;
    }

    private static bool HasValidMagicBytes(string ext, ReadOnlySpan<byte> header)
    {
        return ext switch
        {
            ".png" => header.Length >= 8
                && header[0] == 0x89 && header[1] == 0x50 && header[2] == 0x4E && header[3] == 0x47
                && header[4] == 0x0D && header[5] == 0x0A && header[6] == 0x1A && header[7] == 0x0A,

            ".jpg" or ".jpeg" => header.Length >= 3
                && header[0] == 0xFF && header[1] == 0xD8 && header[2] == 0xFF,

            ".gif" => header.Length >= 6
                && header[0] == (byte)'G' && header[1] == (byte)'I' && header[2] == (byte)'F'
                && header[3] == (byte)'8' && (header[4] == (byte)'7' || header[4] == (byte)'9')
                && header[5] == (byte)'a',

            ".webp" => header.Length >= 12
                && header[0] == (byte)'R' && header[1] == (byte)'I' && header[2] == (byte)'F' && header[3] == (byte)'F'
                && header[8] == (byte)'W' && header[9] == (byte)'E' && header[10] == (byte)'B' && header[11] == (byte)'P',

            ".mp4" => header.Length >= 8
                && header[4] == (byte)'f' && header[5] == (byte)'t' && header[6] == (byte)'y' && header[7] == (byte)'p',

            ".webm" => header.Length >= 4
                && header[0] == 0x1A && header[1] == 0x45 && header[2] == 0xDF && header[3] == 0xA3,

            _ => false
        };
    }
}
