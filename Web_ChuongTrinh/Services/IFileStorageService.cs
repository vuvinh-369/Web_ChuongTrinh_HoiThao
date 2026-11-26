using Microsoft.AspNetCore.Http;

namespace Web_ChuongTrinh.Services;

public interface IFileStorageService
{
    Task<string> SaveImageAsync(IFormFile file, string subfolder, CancellationToken ct = default);
    Task<string> SaveMediaAsync(IFormFile file, string subfolder, CancellationToken ct = default);
    void DeleteUploadedFileIfLocal(string? relativePath);
}
