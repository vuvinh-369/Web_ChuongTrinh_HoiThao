using System.ComponentModel.DataAnnotations;

namespace Web_ChuongTrinh.Models.Entities
{
    public class AdminUser
    {
        public int Id { get; set; }

        [Required, MaxLength(64)]
        public string Username { get; set; } = string.Empty;

        [Required, MaxLength(512)]
        public string PasswordHash { get; set; } = string.Empty;

        [Required, MaxLength(128)]
        public string DisplayName { get; set; } = string.Empty;

        [Required, MaxLength(32)]
        public string Role { get; set; } = "Admin";

        public bool IsActive { get; set; } = true;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }
}
