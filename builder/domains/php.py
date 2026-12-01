"""PHP 8.3+ Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="php-001",
        domain="PHP",
        task_type="security_audit",
        difficulty="master",
        subtopics=["PDO", "Argon2id", "session-fixation", "timing-attack", "PHP-8.3"],
        user_prompt=(
            "Write a modern PHP 8.3 authentication service using PDO and native sessions. "
            "It must prevent SQL injection (including emulated-prepare edge cases), use Argon2id "
            "with transparent rehash upgrades, defend against user-enumeration timing attacks, "
            "and stop session fixation and cookie theft."
        ),
        thinking=r"""1. Deconstruct Security Requirements & Subtle PHP Pitfalls:
- PHP 8.3 with `declare(strict_types=1);`.
- PDO configured securely (`ATTR_EMULATE_PREPARES => false`, `ATTR_ERRMODE => ERRMODE_EXCEPTION`, `ATTR_DEFAULT_FETCH_MODE => FETCH_ASSOC`, explicit `charset=utf8mb4` in DSN!).
  - Why is `ATTR_EMULATE_PREPARES => false` critical? With emulated prepares (`true`, MySQL PDO default!), PHP substitutes placeholders client-side and under rare multi-byte charset/configuration mismatches or dynamic `LIMIT` bindings can behave unexpectedly or weaken true server-side separation of query plan and data. Native prepared statements keep SQL structure strictly isolated on the MySQL server!
- Password hashing:
  - Prefer `PASSWORD_ARGON2ID` (with fallback check `defined('PASSWORD_ARGON2ID')` -> `PASSWORD_BCRYPT` only if PHP was compiled without libsodium/argon2, though PHP 8.3 standard builds support Argon2id).
  - Always check `password_needs_rehash($storedHash, $algo, $options)` AFTER successful `password_verify()` and transparently upgrade the stored hash in DB so legacy bcrypt/weak hashes seamlessly migrate to stronger Argon2id parameters!
- **Subtle User-Enumeration Timing Attack!**
  If a user submits `nonexistent@example.com`, returning immediately in 1ms while an existing user takes 80ms (due to Argon2id `password_verify`) lets an attacker enumerate valid account emails by measuring response latency!
  Fix: Always run `password_verify($password, $dummyHash)` when the user row is NOT found, using a valid pre-computed Argon2id dummy hash with the exact same cost parameters! That equalizes timing between missing-user and wrong-password paths!
- **Session Fixation & Cookie Hijacking Prevention!**
  - Configure session cookie params BEFORE `session_start()`:
    - `lifetime => 0` (or explicit), `path => '/'`, `secure => true`, `httponly => true`, `samesite => 'Lax'` (or `'Strict'`).
    - Enforce `session.use_strict_mode = 1` (rejects attacker-supplied uninitialized session IDs!) and `session.use_only_cookies = 1` (blocks session IDs leaked in URL query strings!).
  - Immediately upon successful login, call `session_regenerate_id(true)` (`true` deletes the old session file on server!) BEFORE storing `$_SESSION['user_id']`!
  - On logout, clear `$_SESSION = []`, expire the session cookie, and call `session_destroy()`.
- **Input Edge Cases**:
  - Normalize email (`strtolower(trim($email))`).
  - Cap password length (e.g., max 1024 bytes) to prevent password-hashing CPU DoS!
  - Remember: NEVER `trim()` passwords (leading/trailing spaces may be intentional user passphrases!).

2. Mental Dry-Run:
- Register: validates email, checks password >= 12 chars and <= 1024 bytes, hashes with `PASSWORD_ARGON2ID`, inserts via native prepared statement.
- Login (nonexistent email): fetches `false`, runs `password_verify($password, DUMMY_ARGON2ID_HASH)` (~same CPU cost), returns `null` (generic "Invalid credentials").
- Login (valid email, valid password, old cost): `password_verify` returns `true`, `password_needs_rehash` returns `true` -> updates DB hash -> calls `session_regenerate_id(true)` -> sets `$_SESSION['user_id']` and `$_SESSION['auth_at'] = time()`.
- Check PHP 8.3 syntax: `final readonly class` / typed class constants (`private const string ...` valid in PHP 8.3!), strict types, zero deprecation warnings.""",
        answer=r"""A secure PHP 8.3 authentication service must disable PDO emulated prepares, equalize password-verification timing for nonexistent accounts, transparently upgrade hashes with `password_needs_rehash()`, and harden session lifecycles with `use_strict_mode` and `session_regenerate_id(true)`.

```php
<?php

declare(strict_types=1);

namespace App\Security;

use PDO;
use RuntimeException;

final class AuthService
{
    private const int MIN_PASSWORD_LENGTH = 12;
    private const int MAX_PASSWORD_BYTES = 1024;

    /** @var array{memory_cost: int, time_cost: int, threads: int} */
    private const array ARGON_OPTIONS = [
        'memory_cost' => 65536, // 64 MiB
        'time_cost'   => 3,
        'threads'     => 1,
    ];

    // Valid Argon2id hash with identical cost params used to equalize timing when a user is not found
    private const string DUMMY_HASH =
        '$argon2id$v=19$m=65536,t=3,p=1$c29tZXNhbHR2YWx1ZTEyMw$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA';

    public function __construct(private readonly PDO $pdo) {}

    public static function createSecurePdo(
        string $host,
        string $dbName,
        string $user,
        string $password
    ): PDO {
        $dsn = sprintf('mysql:host=%s;dbname=%s;charset=utf8mb4', $host, $dbName);

        return new PDO($dsn, $user, $password, [
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            // Native server-side prepared statements (never client-side emulation)
            PDO::ATTR_EMULATE_PREPARES   => false,
        ]);
    }

    public static function startHardenedSession(): void
    {
        if (session_status() === PHP_SESSION_ACTIVE) {
            return;
        }

        // Reject attacker-supplied uninitialized session IDs & ban URL-based session IDs
        ini_set('session.use_strict_mode', '1');
        ini_set('session.use_only_cookies', '1');
        ini_set('session.cookie_httponly', '1');

        session_set_cookie_params([
            'lifetime' => 0,
            'path'     => '/',
            'secure'   => true,
            'httponly' => true,
            'samesite' => 'Lax',
        ]);

        if (!session_start()) {
            throw new RuntimeException('Failed to initialize session.');
        }
    }

    public function hashPassword(string $password): string
    {
        // Do NOT trim() passwords — spaces may be intentional
        if (mb_strlen($password, 'UTF-8') < self::MIN_PASSWORD_LENGTH) {
            throw new \InvalidArgumentException('Password must be at least 12 characters.');
        }
        if (strlen($password) > self::MAX_PASSWORD_BYTES) {
            throw new \InvalidArgumentException('Password exceeds maximum allowed length.');
        }

        return password_hash($password, PASSWORD_ARGON2ID, self::ARGON_OPTIONS);
    }

    /**
     * Authenticates credentials and regenerates session ID on success.
     * Returns authenticated user ID or null on failure (never leaks whether email exists).
     */
    public function login(string $email, string $password): ?int
    {
        $normalizedEmail = mb_strtolower(trim($email), 'UTF-8');
        if ($normalizedEmail === '' || strlen($password) > self::MAX_PASSWORD_BYTES) {
            return null;
        }

        $stmt = $this->pdo->prepare(
            'SELECT id, password_hash, is_active FROM users WHERE email = :email LIMIT 1'
        );
        $stmt->execute([':email' => $normalizedEmail]);
        $user = $stmt->fetch();

        if ($user === false) {
            // Equalize response time to prevent email-enumeration timing attacks
            password_verify($password, self::DUMMY_HASH);
            return null;
        }

        $storedHash = (string) $user['password_hash'];
        if (!password_verify($password, $storedHash) || !(bool) $user['is_active']) {
            return null;
        }

        $userId = (int) $user['id'];

        // Transparently upgrade hash if algorithm or cost parameters increased
        if (password_needs_rehash($storedHash, PASSWORD_ARGON2ID, self::ARGON_OPTIONS)) {
            $upgradedHash = password_hash($password, PASSWORD_ARGON2ID, self::ARGON_OPTIONS);
            $updateStmt = $this->pdo->prepare(
                'UPDATE users SET password_hash = :hash WHERE id = :id'
            );
            $updateStmt->execute([':hash' => $upgradedHash, ':id' => $userId]);
        }

        self::startHardenedSession();
        // Prevent session fixation by issuing a fresh session ID and deleting the old one
        session_regenerate_id(true);
        $_SESSION['user_id'] = $userId;
        $_SESSION['authenticated_at'] = time();

        return $userId;
    }

    public function logout(): void
    {
        self::startHardenedSession();
        $_SESSION = [];

        $params = session_get_cookie_params();
        setcookie(
            session_name(),
            '',
            [
                'expires'  => time() - 42000,
                'path'     => $params['path'],
                'domain'   => $params['domain'],
                'secure'   => (bool) $params['secure'],
                'httponly' => (bool) $params['httponly'],
                'samesite' => $params['samesite'] ?: 'Lax',
            ]
        );

        session_destroy();
    }
}
```

### Security Pitfalls Eliminated
- **No SQL injection via emulated prepares**: `PDO::ATTR_EMULATE_PREPARES => false` enforces native prepared statements with `utf8mb4`.
- **No user enumeration via latency**: Missing accounts still run an Argon2id verification against `DUMMY_HASH`.
- **No session fixation**: `session.use_strict_mode = 1` combined with `session_regenerate_id(true)` invalidates any attacker-planted session token on login.""",
    ),
    CodingExample(
        id="php-002",
        domain="PHP",
        task_type="security_audit",
        difficulty="master",
        subtopics=["file-upload", "RCE", "path-traversal", "finfo", "GD-reencode", "polyglot"],
        user_prompt=(
            "Find every vulnerability in this PHP avatar upload handler and rewrite it so it is "
            "immune to Remote Code Execution (RCE), path traversal, polyglot image payloads, "
            "and DoS attacks:\n\n"
            "```php\n"
            "<?php\n"
            "$file = $_FILES['avatar'];\n"
            "if ($file['type'] === 'image/jpeg' || $file['type'] === 'image/png') {\n"
            "  $dest = __DIR__ . '/public/uploads/' . $file['name'];\n"
            "  move_uploaded_file($file['tmp_name'], $dest);\n"
            "  echo 'Uploaded to /uploads/' . $file['name'];\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Audit EVERY Vulnerability in the Original 7-Line Handler:

- **Critical Vulnerability 1: Trusting `$_FILES['avatar']['type']`!**
  `$_FILES['avatar']['type']` comes straight from the attacker's HTTP `Content-Type` header! An attacker uploads `shell.php` with `Content-Type: image/jpeg` -> instant **Remote Code Execution (RCE)**!
- **Critical Vulnerability 2: Trusting `$_FILES['avatar']['name']` (Path Traversal + RCE + Double Extension + Stored XSS)!**
  1. Path Traversal: filename `../../config.php` or `../index.php` overwrites application source code!
  2. Double extensions / Apache `AddHandler` quirks: `evil.php.jpg` or `.htaccess` upload inside `/public/uploads/` executes PHP!
  3. XSS in response: `echo 'Uploaded to /uploads/' . $file['name']` reflects raw unescaped filename directly into HTML!
- **Critical Vulnerability 3: Missing `$_FILES['avatar']['error']` & `is_uploaded_file()` Validation!**
  Also, what if an attacker sends `avatar[]=...` (array parameter instead of single file!)? Checking `isset($_FILES['avatar']['error']) && is_int($_FILES['avatar']['error'])` catches multi-file parameter corruption attacks!
- **Critical Vulnerability 4: Missing File Size & Pixel Dimension (Decompression Bomb) Checks!**
  A tiny 40KB PNG can decompress to a `30000 x 30000` pixel image consuming **3.6 GB of RAM** in GD/Imagick (ImageMagick/GD decompression bomb DoS)! Must check `getimagesize()` dimensions BEFORE decoding into memory!
- **Critical Vulnerability 5: Polyglot Images & EXIF GPS/PHP Payload Injection!**
  Even if `finfo` confirms `image/jpeg`, a valid JPEG can contain embedded `<?php system($_GET['c']); ?>` inside EXIF comments (polyglot file) OR leak user home GPS coordinates!
  Fix: **Re-encode** the image from pixels into a brand-new canvas using GD (`imagecreatefromjpeg`/`imagecreatefrompng`/`imagecreatefromwebp` -> `imagecreatetruecolor` -> `imagecopyresampled` -> `imagewebp`/`imagejpeg`), which strips 100% of EXIF metadata, comments, and embedded PHP payloads!
- **Critical Vulnerability 6: Storing Uploads Inside Executable Webroot!**
  Store processed uploads outside PHP-executable webroot (or serve from dedicated static bucket/domain with `Content-Disposition`, `X-Content-Type-Options: nosniff`, and PHP execution disabled in web server config), using a **server-generated cryptographically random filename** (`bin2hex(random_bytes(16)) . '.webp'`)—NEVER reusing any part of the user's original filename!

2. Verify Edge Cases in GD Re-Encoding:
- Preserve PNG/WebP transparency cleanly (`imagealphablending($canvas, false); imagesavealpha($canvas, true);`) if outputting WebP/PNG!
- Check `$src === false` (corrupt/truncated image masquerading with valid magic bytes!).
- Verify `UPLOAD_ERR_OK` explicitly and reject `filesize($tmpPath) > MAX_BYTES` (never trust `$_FILES['size']` alone!).
- Verify atomic write (write to temp file, `chmod(..., 0644)`, then `rename()`).
- In PHP 8+, `GdImage` objects are automatically freed when out of scope (and `imagedestroy()` is deprecated in PHP 8.5/no-op in 8.0+, so letting `$src = null; $canvas = null;` or scope exit clean them up is clean modern PHP 8.3!).

3. Mental Dry-Run:
- Attacker uploads `../../shell.php` with `Content-Type: image/jpeg` -> `finfo` detects `text/x-php` -> rejected with 400!
- Attacker uploads valid JPEG with `<?php ... ?>` in EXIF comment -> `finfo` passes -> dimensions validated (<= 4096x4096) -> GD decodes pixels and writes brand-new WebP file named `a3f9...81c2.webp` -> EXIF + PHP payload completely obliterated!
- Attacker uploads 50KB 20000x20000 PNG decompression bomb -> `getimagesize()` rejects BEFORE `imagecreatefrompng()` ever allocates RAM!""",
        answer=r"""The original script is critically vulnerable to **Remote Code Execution (RCE)** (`$_FILES['type']` is attacker-controlled), **Path Traversal** (`../` in `$file['name']`), **Reflected XSS** (unescaped `echo`), **Decompression Bomb OOM**, and **EXIF/Polyglot payload injection**.

### Hardened PHP 8.3 Avatar Uploader
```php
<?php

declare(strict_types=1);

namespace App\Upload;

use finfo;
use RuntimeException;

final readonly class AvatarUploadService
{
    private const int MAX_FILE_BYTES = 5 * 1024 * 1024; // 5 MiB
    private const int MAX_INPUT_DIMENSION = 4096;       // Blocks decompression bombs
    private const int OUTPUT_SIZE = 512;

    /** @var array<string, string> */
    private const array ALLOWED_MIMES = [
        'image/jpeg' => 'jpg',
        'image/png'  => 'png',
        'image/webp' => 'webp',
    ];

    public function __construct(
        private string $storageDir // Place OUTSIDE PHP-executable webroot
    ) {}

    /**
     * Validates, re-encodes (stripping EXIF & polyglot payloads), and stores an avatar.
     * Returns the safe server-generated filename.
     *
     * @param array<string, mixed> $uploadedFile Entry from $_FILES['avatar']
     */
    public function handleUpload(array $uploadedFile): string
    {
        // 1. Guard against malformed multi-file array payloads (avatar[]=...)
        if (!isset($uploadedFile['error']) || !is_int($uploadedFile['error'])) {
            throw new \InvalidArgumentException('Invalid upload structure.');
        }

        if ($uploadedFile['error'] !== UPLOAD_ERR_OK) {
            throw new \InvalidArgumentException('File upload failed with error code: ' . $uploadedFile['error']);
        }

        $tmpPath = (string) ($uploadedFile['tmp_name'] ?? '');
        if ($tmpPath === '' || !is_uploaded_file($tmpPath)) {
            throw new RuntimeException('Rejected non-uploaded temporary file.');
        }

        // 2. Verify real byte size on disk (never trust client-reported size)
        $actualSize = filesize($tmpPath);
        if ($actualSize === false || $actualSize === 0 || $actualSize > self::MAX_FILE_BYTES) {
            throw new \InvalidArgumentException('Avatar must be between 1 byte and 5 MiB.');
        }

        // 3. Sniff actual file magic bytes via finfo (never trust $_FILES['type'] or filename)
        $finfo = new finfo(FILEINFO_MIME_TYPE);
        $detectedMime = $finfo->file($tmpPath);
        if (!is_string($detectedMime) || !isset(self::ALLOWED_MIMES[$detectedMime])) {
            throw new \InvalidArgumentException('Unsupported image format.');
        }

        // 4. Inspect pixel dimensions BEFORE decoding into memory (blocks pixel-flood OOM bombs)
        $imageInfo = @getimagesize($tmpPath);
        if ($imageInfo === false) {
            throw new \InvalidArgumentException('Corrupted or invalid image header.');
        }
        [$width, $height] = $imageInfo;
        if (
            $width < 1 || $height < 1 ||
            $width > self::MAX_INPUT_DIMENSION || $height > self::MAX_INPUT_DIMENSION
        ) {
            throw new \InvalidArgumentException('Image dimensions exceed allowed bounds.');
        }

        // 5. Decode and re-encode onto a clean canvas to obliterate EXIF, GPS, and polyglot PHP payloads
        $src = match ($detectedMime) {
            'image/jpeg' => @imagecreatefromjpeg($tmpPath),
            'image/png'  => @imagecreatefrompng($tmpPath),
            'image/webp' => @imagecreatefromwebp($tmpPath),
            default      => false,
        };
        if ($src === false) {
            throw new \InvalidArgumentException('Failed to decode image pixel data.');
        }

        // Compute centered square crop / scale
        $side = min($width, $height);
        $srcX = intdiv($width - $side, 2);
        $srcY = intdiv($height - $side, 2);

        $canvas = imagecreatetruecolor(self::OUTPUT_SIZE, self::OUTPUT_SIZE);
        if ($canvas === false) {
            throw new RuntimeException('Unable to allocate output image canvas.');
        }

        imagealphablending($canvas, false);
        imagesavealpha($canvas, true);
        $transparent = imagecolorallocatealpha($canvas, 0, 0, 0, 127);
        imagefilledrectangle($canvas, 0, 0, self::OUTPUT_SIZE, self::OUTPUT_SIZE, $transparent);

        if (!imagecopyresampled(
            $canvas,
            $src,
            0,
            0,
            $srcX,
            $srcY,
            self::OUTPUT_SIZE,
            self::OUTPUT_SIZE,
            $side,
            $side
        )) {
            throw new RuntimeException('Failed to resample avatar.');
        }

        // 6. Generate an unpredictable filename — discard the user's filename completely
        $safeFilename = bin2hex(random_bytes(16)) . '.webp';
        $finalPath = rtrim($this->storageDir, DIRECTORY_SEPARATOR) . DIRECTORY_SEPARATOR . $safeFilename;
        $stagingPath = $finalPath . '.tmp';

        if (!is_dir($this->storageDir) && !mkdir($this->storageDir, 0750, true) && !is_dir($this->storageDir)) {
            throw new RuntimeException('Upload directory is unavailable.');
        }

        if (!imagewebp($canvas, $stagingPath, 85)) {
            @unlink($stagingPath);
            throw new RuntimeException('Failed to encode sanitized avatar.');
        }

        chmod($stagingPath, 0640);
        if (!rename($stagingPath, $finalPath)) {
            @unlink($stagingPath);
            throw new RuntimeException('Failed to commit avatar file.');
        }

        return $safeFilename;
    }
}
```

### Defense-in-Depth Deployment Notes
- Return JSON (`header('Content-Type: application/json; charset=utf-8'); echo json_encode(['avatar' => $safeFilename]);`)—never echo raw filenames into HTML.
- Serve avatars from a separate static domain/bucket (or a PHP-disabled Nginx/Apache location block) with `X-Content-Type-Options: nosniff`.""",
    ),
    CodingExample(
        id="php-003",
        domain="PHP",
        task_type="security_audit",
        difficulty="master",
        subtopics=["CSRF", "XSS", "escaping", "CSP", "hash_equals", "templates"],
        user_prompt=(
            "Build a context-aware escaping & CSRF protection helper class in PHP 8.3 for "
            "server-rendered HTML templates. Explicitly handle HTML body, HTML attributes, "
            "safe URL links (blocking `javascript:` XSS), inline JSON data islands, and "
            "timing-safe CSRF verification."
        ),
        thinking=r"""1. Deconstruct All Context-Aware XSS & CSRF Pitfalls:
Developers often think calling `htmlspecialchars($val)` everywhere prevents XSS. **FALSE!**
Let's check every distinct HTML rendering context:
1. **HTML Body & Quoted Attributes**:
   - `htmlspecialchars($val, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8')`!
   - Why `ENT_QUOTES`? Without `ENT_QUOTES`, single quotes `'` are NOT escaped, allowing breakout of `<input value='$val'>`!
   - Why `ENT_SUBSTITUTE`? Invalid UTF-8 byte sequences otherwise make `htmlspecialchars` return an empty string (or fail silently)—`ENT_SUBSTITUTE` replaces invalid bytes safely with U+FFFD!
   - Note: ALWAYS quote HTML attributes (`value="<?= Esc::attr($v) ?>"`). Unquoted attributes (`value=<?= ... ?>`) allow breakout with a space (`x autofocus onfocus=alert(1)`) even when quotes are escaped!
2. **URL Context (`<a href="...">`, `<img src="...">`)**:
   - **HUGE XSS TRAP**: `htmlspecialchars('javascript:alert(1)')` returns `'javascript:alert(1)'` UNCHANGED! Clicking `<a href="javascript:alert(1)">` executes JS immediately!
   - Also beware leading whitespace/control chars (`" \t\njavascript:alert(1)"`), mixed case (`JaVaScRiPt:`), and protocol-relative URLs (`//evil.com`) if you only expect relative paths!
   - Fix: Trim ASCII control chars (`\x00-\x20`), parse with `parse_url()`, and allow ONLY relative paths starting with `/` (NOT `//`!) OR strictly allowlisted schemes (`https`, `http`, `mailto`), returning `'#'` (or `''`) on any disallowed scheme, THEN run `htmlspecialchars(..., ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8')`!
3. **JSON Inside `<script>` Tag**:
   - Standard `json_encode($data)` does NOT escape `</script>`!
   - Fix: `json_encode($data, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR)`! Every `<`, `>`, `&`, `'`, `"` is escaped to `\u003C` etc., making script-tag breakout mathematically impossible!
4. **CSRF Protection (Synchronizer Token Pattern)**:
   - Generate cryptographically random 32-byte token (`bin2hex(random_bytes(32))`) stored in `$_SESSION['csrf_token']`.
   - Verify with **`hash_equals($expected, $submitted)`** (NEVER `===` or `==`! `==` even suffers from PHP magic-hash type juggling in edge cases, and `===` leaks timing!).
   - Reject non-string submitted values (e.g., attacker submits `csrf_token[]=1` array -> `is_string()` check!).
   - Pair with `SameSite=Lax` cookies AND HTTP `Content-Security-Policy` with per-request cryptographic nonces (`base64_encode(random_bytes(16))`)!

2. Mental Dry-Run:
- `Security::safeUrl("  \nJaVaScRiPt:alert(1)")` -> strips control chars -> scheme `javascript` not in `['http', 'https', 'mailto']` -> returns `'#'`!
- `Security::safeUrl("//evil.com/phish")` -> starts with `//` (protocol-relative host!) -> rejected unless explicitly allowed -> returns `'#'`!
- `Security::safeUrl("/dashboard?tab=a&b=2")` -> valid relative path -> returns `'/dashboard?tab=a&amp;b=2'`!
- `Security::jsonForScript(['msg' => '</script><script>alert(1)</script>'])` -> returns `'{"msg":"\u003C\/script\u003E\u003Cscript\u003Ealert(1)\u003C\/script\u003E"}'`!
- `Security::verifyCsrf($_POST['csrf_token'] ?? null)` -> checks session active, both non-empty strings, compares with `hash_equals()`!""",
        answer=r"""Calling `htmlspecialchars()` blindly is not enough to stop XSS: it does not neutralize `javascript:` URLs in `href` attributes, and `json_encode()` without hex flags allows `</script>` breakout inside `<script>` tags. Below is a context-aware escaping, CSP nonce, and CSRF helper for PHP 8.3.

```php
<?php

declare(strict_types=1);

namespace App\Security;

use JsonException;
use RuntimeException;

final class TemplateSecurity
{
    private const int HTML_FLAGS = ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5;
    private const array ALLOWED_URL_SCHEMES = ['https', 'http', 'mailto'];

    /**
     * Escapes text for HTML body and QUOTED HTML attributes (always wrap attributes in quotes).
     */
    public static function html(string $value): string
    {
        return htmlspecialchars($value, self::HTML_FLAGS, 'UTF-8');
    }

    /**
     * Sanitizes and HTML-escapes a URL for href/src attributes.
     * Blocks javascript:, vbscript:, data:, control-char bypasses, and protocol-relative // URLs.
     */
    public static function safeUrl(string $rawUrl, string $fallback = '#'): string
    {
        // Strip leading/trailing whitespace and ASCII control chars (browsers ignore them before schemes)
        $cleaned = preg_replace('/^[\x00-\x20]+|[\x00-\x20]+$/', '', $rawUrl) ?? '';
        if ($cleaned === '') {
            return self::html($fallback);
        }

        // Allow strictly local relative paths starting with a single '/' (reject protocol-relative '//')
        if (str_starts_with($cleaned, '/') && !str_starts_with($cleaned, '//')) {
            return self::html($cleaned);
        }

        // Allow local hash fragments
        if (str_starts_with($cleaned, '#')) {
            return self::html($cleaned);
        }

        $parsed = parse_url($cleaned);
        if ($parsed === false || !isset($parsed['scheme'])) {
            return self::html($fallback);
        }

        $scheme = strtolower($parsed['scheme']);
        if (!in_array($scheme, self::ALLOWED_URL_SCHEMES, true)) {
            return self::html($fallback);
        }

        return self::html($cleaned);
    }

    /**
     * Safely encodes PHP data for embedding inside <script type="application/json"> or JSON-LD.
     * JSON_HEX_* flags neutralize </script>, HTML entities, and quote breakouts.
     *
     * @throws JsonException
     */
    public static function jsonForScript(mixed $data): string
    {
        return json_encode(
            $data,
            JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR
        );
    }

    /**
     * Generates a per-request CSP nonce and emits a strict Content-Security-Policy header.
     */
    public static function emitStrictCspHeader(): string
    {
        $nonce = base64_encode(random_bytes(16));
        header(sprintf(
            "Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-%s'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
            $nonce
        ));
        return $nonce;
    }

    /**
     * Returns (or initializes) the per-session CSRF synchronizer token.
     */
    public static function csrfToken(): string
    {
        if (session_status() !== PHP_SESSION_ACTIVE) {
            throw new RuntimeException('Session must be active before generating a CSRF token.');
        }

        if (!isset($_SESSION['csrf_token']) || !is_string($_SESSION['csrf_token'])) {
            $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
        }

        return $_SESSION['csrf_token'];
    }

    public static function csrfField(): string
    {
        return sprintf(
            '<input type="hidden" name="csrf_token" value="%s" />',
            self::html(self::csrfToken())
        );
    }

    /**
     * Constant-time CSRF token verification immune to array-payload and timing attacks.
     */
    public static function verifyCsrf(mixed $submittedToken): bool
    {
        if (session_status() !== PHP_SESSION_ACTIVE) {
            return false;
        }

        $expected = $_SESSION['csrf_token'] ?? null;
        if (!is_string($expected) || $expected === '' || !is_string($submittedToken) || $submittedToken === '') {
            return false;
        }

        return hash_equals($expected, $submittedToken);
    }
}
```

### Template Usage Example
```php
<?php $nonce = TemplateSecurity::emitStrictCspHeader(); ?>
<form method="POST" action="/profile">
  <?= TemplateSecurity::csrfField() ?>
  <a href="<?= TemplateSecurity::safeUrl($userWebsite) ?>">
    <?= TemplateSecurity::html($userName) ?>
  </a>
</form>
<script type="application/json" id="boot-data" nonce="<?= TemplateSecurity::html($nonce) ?>">
  <?= TemplateSecurity::jsonForScript($bootPayload) ?>
</script>
```""",
    ),
    CodingExample(
        id="php-004",
        domain="PHP",
        task_type="optimization",
        difficulty="master",
        subtopics=["CLI", "unbuffered-query", "generators", "batch-insert", "pcntl", "memory"],
        user_prompt=(
            "Our PHP CLI migration script crashes with `Allowed memory size of 256MB exhausted` "
            "when migrating 8 million rows from an `events_legacy` MySQL table into `events_v2`. "
            "Explain why PDO buffered queries cause OOM even when using `fetch()`, and write a "
            "constant-memory, chunked, resumable, SIGTERM-safe PHP 8.3 CLI migrator."
        ),
        thinking=r"""1. Diagnose Why `while ($row = $stmt->fetch())` STILL OOMs in PHP + MySQL PDO!
- **The Hidden PDO MySQL Trap**:
  By default, PHP's `pdo_mysql` driver sets **`PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => true`**!
  That means the moment `$stmt->execute()` runs on an 8-million-row `SELECT`, the MySQL client library (`mysqlnd`) pulls **ALL 8 MILLION ROWS into PHP memory upfront** BEFORE your `while ($row = $stmt->fetch())` loop even executes iteration #1!
- **Wait — Catch the SECOND Hidden Trap with Unbuffered Queries!**
  If you disable buffered queries (`PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => false`) on a single `$pdo` connection and try to run an `INSERT` on that **exact same PDO connection** while the unbuffered `SELECT` cursor is still open -> MySQL throws:
  `SQLSTATE[HY000]: General error: 2014 Cannot execute queries while other unbuffered queries are active`!!
  **HUGE CATCH!** There are two master-class solutions:
  1. **Two separate PDO connections** (`$readPdo` unbuffered + `$writePdo` buffered), OR
  2. **Keyset Pagination (`WHERE id > :lastId ORDER BY id ASC LIMIT 2000`)** — WAIT A SECOND! Compare both!
     - Unbuffered query holds a single long-running read snapshot/connection for hours (can hit `net_write_timeout` / `wait_timeout`, cannot resume easily if killed at row 6,000,000!).
     - **Keyset Pagination (`WHERE id > :lastId ORDER BY id ASC LIMIT 2000`)** is:
       - **O(1) constant memory** (only 2,000 rows in RAM at any instant!)
       - **Zero `OFFSET` scan penalty** (uses primary key B+Tree index directly: O(log N) seek!)
       - **Naturally resumable** (checkpoint `:lastId` after each committed batch!)
       - **Zero `Cannot execute queries while other unbuffered queries are active` error!**
       - **Doesn't hold long-running MVCC undo history snapshots** that bloat InnoDB purge lag!
     Let's explain BOTH the PDO unbuffered query trap (and the two-connection requirement) AND implement the production-grade **Keyset-Paginated Generator + Multi-Row Batch Insert + `pcntl_signal` Graceful Shutdown** migrator!

2. Exhaustive Edge-Case Audit for the CLI Migrator:
- **Edge Case 1: Slow single-row `INSERT` inside a loop!**
  8 million individual `INSERT` round-trips take hours. Multi-row batch `INSERT INTO events_v2 (...) VALUES (?, ?, ?), (?, ?, ?), ...` with `INSERT IGNORE` or `ON DUPLICATE KEY UPDATE` (idempotent on restart!) inside a transaction per 1,000-row batch runs 20–50x faster!
- **Edge Case 2: MySQL `max_prepared_stmt_count` & Placeholder Limit (65,535 placeholders)!**
  With 4 columns × 1,000 rows = 4,000 placeholders (well below MySQL's 65,535 parameter limit!). Never make batch size 20,000 × 5 cols = 100,000 placeholders or MySQL rejects it!
- **Edge Case 3: Graceful `SIGTERM` / `SIGINT` Handling!**
  In PHP 7.1+/8.3 CLI, enable `pcntl_async_signals(true)` and register signal handlers setting `$shouldStop = true`. Check `$shouldStop` **between** committed batches (never abort mid-batch!) so resuming from `$lastId` is 100% consistent! Guard with `function_exists('pcntl_async_signals')` in case `ext-pcntl` isn't loaded (e.g., Windows).
- **Edge Case 4: Idempotent Re-Run / Resume Safety!**
  Using `INSERT INTO events_v2 (id, ...) VALUES ... ON DUPLICATE KEY UPDATE id = id` (or `INSERT IGNORE` carefully—note `INSERT IGNORE` also silences data truncation/type errors! Better: `ON DUPLICATE KEY UPDATE updated_at = VALUES(updated_at)` or `id = id` so real schema errors still fail loudly while duplicate PKs are safely skipped!).
- **Edge Case 5: Memory Cleanup!**
  Use a `Generator` (`yield`) to stream batches cleanly, clear batch arrays after each flush, and verify `memory_get_usage(true)` stays completely flat across millions of rows!

3. Mental Dry-Run:
- Start with `--resume-after-id=0`, `batchSize=1000`.
- Generator queries `WHERE id > :lastId ORDER BY id ASC LIMIT 1000`.
- Empty result -> breaks cleanly.
- Non-empty batch -> transforms rows -> builds parameterized multi-row `INSERT` inside `$pdo->beginTransaction()` -> commits -> updates `$lastId = (int) end($rows)['id']` -> logs progress & RSS memory.
- `SIGTERM` arrives mid-batch -> batch finishes and commits cleanly -> loop checks `$shouldStop`, prints exact `--resume-after-id=<lastId>` checkpoint, exits `0`!""",
        answer=r"""### Why `while ($row = $stmt->fetch())` Still Exhausts 256MB
By default, `pdo_mysql` enables **`PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => true`**, which downloads all 8 million rows into PHP's client memory inside `execute()` before your `fetch()` loop even starts.

While disabling buffered queries (`MYSQL_ATTR_USE_BUFFERED_QUERY => false`) solves single-query buffering, it introduces two new problems: (1) you must open a **second** PDO connection for writes (otherwise MySQL throws error `2014: Cannot execute queries while other unbuffered queries are active`), and (2) long-running unbuffered cursors bloat InnoDB undo logs and cannot easily resume after a crash.

For multi-million-row migrations, **Primary-Key Keyset Pagination + Generators + Chunked Multi-Row Transactions** is strictly superior: O(1) memory, O(log N) index seeks, idempotent resumability, and zero InnoDB history-list bloat.

### Production PHP 8.3 Constant-Memory CLI Migrator
```php
<?php

declare(strict_types=1);

namespace App\Cli;

use Generator;
use PDO;
use Throwable;

final class EventMigrator
{
    private bool $shouldStop = false;

    public function __construct(
        private readonly PDO $pdo,
        private readonly int $batchSize = 1000
    ) {
        if ($this->batchSize < 1 || $this->batchSize > 5000) {
            throw new \InvalidArgumentException('batchSize must be between 1 and 5000.');
        }

        if (function_exists('pcntl_async_signals')) {
            pcntl_async_signals(true);
            pcntl_signal(SIGTERM, fn () => $this->shouldStop = true);
            pcntl_signal(SIGINT, fn () => $this->shouldStop = true);
        }
    }

    /**
     * Streams batches using primary-key keyset pagination (zero OFFSET scan, O(1) memory).
     *
     * @return Generator<int, list<array<string, mixed>>>
     */
    private function streamBatches(int $startAfterId): Generator
    {
        $lastId = $startAfterId;
        $stmt = $this->pdo->prepare(
            'SELECT id, user_id, payload, created_at
             FROM events_legacy
             WHERE id > :last_id
             ORDER BY id ASC
             LIMIT :limit'
        );

        while (!$this->shouldStop) {
            $stmt->bindValue(':last_id', $lastId, PDO::PARAM_INT);
            $stmt->bindValue(':limit', $this->batchSize, PDO::PARAM_INT);
            $stmt->execute();

            $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
            $stmt->closeCursor();

            if ($rows === []) {
                break;
            }

            $lastId = (int) $rows[array_key_last($rows)]['id'];
            yield $lastId => $rows;
        }
    }

    /**
     * Migrates rows in idempotent multi-row transactions.
     * Returns the last committed legacy ID for safe resumption.
     */
    public function run(int $resumeAfterId = 0): int
    {
        $lastCommittedId = $resumeAfterId;
        $totalMigrated = 0;

        foreach ($this->streamBatches($resumeAfterId) as $batchMaxId => $rows) {
            $this->insertBatchIdempotently($rows);

            $lastCommittedId = $batchMaxId;
            $totalMigrated += count($rows);

            if ($totalMigrated % 50_000 === 0) {
                $memMb = round(memory_get_usage(true) / 1048576, 1);
                fwrite(
                    STDOUT,
                    sprintf("Migrated %d rows (last_id=%d, mem=%s MiB)\n", $totalMigrated, $lastCommittedId, $memMb)
                );
            }
        }

        if ($this->shouldStop) {
            fwrite(STDOUT, sprintf("Graceful stop reached. Resume with --after-id=%d\n", $lastCommittedId));
        }

        return $lastCommittedId;
    }

    /**
     * @param list<array<string, mixed>> $rows
     */
    private function insertBatchIdempotently(array $rows): void
    {
        $placeholders = [];
        $bindings = [];

        foreach ($rows as $row) {
            $placeholders[] = '(?, ?, ?, ?)';
            $bindings[] = (int) $row['id'];
            $bindings[] = (int) $row['user_id'];
            $bindings[] = (string) $row['payload'];
            $bindings[] = (string) $row['created_at'];
        }

        // Avoid INSERT IGNORE (which silently hides data truncation/type errors);
        // ON DUPLICATE KEY no-op keeps retries idempotent while still raising real SQL errors.
        $sql = 'INSERT INTO events_v2 (id, user_id, payload, created_at) VALUES '
            . implode(', ', $placeholders)
            . ' ON DUPLICATE KEY UPDATE id = id';

        $this->pdo->beginTransaction();
        try {
            $stmt = $this->pdo->prepare($sql);
            $stmt->execute($bindings);
            $this->pdo->commit();
        } catch (Throwable $e) {
            if ($this->pdo->inTransaction()) {
                $this->pdo->rollBack();
            }
            throw $e;
        }
    }
}
```

### Key Safeguards
- **Flat RAM footprint**: Only 1,000 rows exist in PHP memory at any instant (4,000 placeholders, safely under MySQL's 65,535 parameter ceiling).
- **Zero silent data corruption**: Uses `ON DUPLICATE KEY UPDATE id = id` instead of `INSERT IGNORE` so duplicate retries are skipped while genuine constraint/truncation errors fail loudly.
- **Clean SIGTERM checkpointing**: Finishes the active transaction cleanly before exiting and prints the exact `--after-id` cursor.""",
    ),
    CodingExample(
        id="php-005",
        domain="PHP",
        task_type="architecture",
        difficulty="advanced",
        subtopics=["PHP-8.3", "readonly", "enums", "match", "value-objects", "strict-types"],
        user_prompt=(
            "Refactor a brittle legacy PHP discount/money calculator that passes raw floats, "
            "magic status strings, and loose `==` comparisons into modern PHP 8.3 domain modeling "
            "using `readonly` Value Objects, Backed Enums, exhaustive `match`, and exact integer "
            "minor-unit arithmetic."
        ),
        thinking=r"""1. Identify All Legacy PHP Pitfalls to Eliminate:
- **Floating-point money drift**: `0.1 + 0.2 !== 0.3` in IEEE 754 floats; rounding `$19.99 * 0.15` loses pennies! Fix: `Money` `final readonly class` storing `int $amountMinorUnits` + `Currency` Backed Enum (`USD`, `EUR`, `GBP`, `JPY`), guarding against cross-currency addition!
- **Magic strings & loose `==` comparisons**:
  - In PHP, `'0e12345' == '0e99999'` or `'100' == 100` (type juggling bugs!).
  - Magic strings like `'PERCENT'` vs `'percent'` cause silent switch fall-throughs!
  - Fix: `enum DiscountType: string` + `match` expression (which uses **strict `===` comparison** AND throws `UnhandledMatchError` if a case is missing—no silent fallthrough!).
- **Integer overflow & rounding bias in percentage discounts**:
  - Computing `$amount * $percent / 100` in float can introduce rounding error or int overflow if `$amount` is huge.
  - Using basis points (`int $basisPoints`, where `10000 = 100.00%`, `1500 = 15.00%`) lets you support fractional percentages like `12.5%` (`1250` bps) with exact integer math or `bcdiv`/half-even rounding (`PHP_ROUND_HALF_EVEN` — banker's rounding!) without arbitrary float error!
  - Clamp discount so final total NEVER goes negative (`max(0, $subtotal - $discount)`)!
- **Negative money / invalid coupon invariants**:
  - Enforce invariants right inside constructors of `readonly` value objects so **illegal states are unrepresentable**!

2. Mental Dry-Run:
- `Money::ofMinorUnits(1999, Currency::USD)` + `Money::ofMinorUnits(500, Currency::EUR)` -> throws `\DomainException` (currency mismatch caught immediately!).
- `Discount::percentageBps(1500)` (15.00% off `$19.99` = 1999 cents): `1999 * 1500 = 2,998,500`; `2,998,500 / 10000 = 299.85` -> `round(..., 0, PHP_ROUND_HALF_EVEN)` = `300` cents ($3.00) -> net `1699` cents ($16.99).
- `Discount::fixed(Money::ofMinorUnits(5000, Currency::USD))` applied to `$19.99` -> clamped cleanly to `$0.00` (never returns `-$30.01`!).
- `Currency::JPY` has `0` decimal places (`¥1000` formats as `JPY 1000`, not `JPY 10.00`!).
- Verify PHP 8.3 syntax: `final readonly class`, `enum ...: string`, typed constants, `match`, strict types.""",
        answer=r"""By replacing raw floats and magic strings with `readonly` Value Objects, Backed Enums, and exhaustive `match` expressions, invalid states (currency mismatches, negative totals, invalid discount codes, float drift) become impossible at both static-analysis and runtime levels.

```php
<?php

declare(strict_types=1);

namespace App\Billing;

use DomainException;
use InvalidArgumentException;

enum Currency: string
{
    case USD = 'USD';
    case EUR = 'EUR';
    case GBP = 'GBP';
    case JPY = 'JPY';

    public function minorUnitDecimals(): int
    {
        return match ($this) {
            self::JPY => 0,
            self::USD, self::EUR, self::GBP => 2,
        };
    }
}

final readonly class Money
{
    public function __construct(
        public int $minorUnits,
        public Currency $currency
    ) {
        if ($minorUnits < 0) {
            throw new InvalidArgumentException('Money minorUnits cannot be negative.');
        }
    }

    public function add(self $other): self
    {
        $this->assertSameCurrency($other);
        if ($this->minorUnits > PHP_INT_MAX - $other->minorUnits) {
            throw new DomainException('Money addition overflow.');
        }
        return new self($this->minorUnits + $other->minorUnits, $this->currency);
    }

    public function subtractClamped(self $other): self
    {
        $this->assertSameCurrency($other);
        return new self(max(0, $this->minorUnits - $other->minorUnits), $this->currency);
    }

    public function format(): string
    {
        $decimals = $this->currency->minorUnitDecimals();
        if ($decimals === 0) {
            return sprintf('%s %d', $this->currency->value, $this->minorUnits);
        }
        $divisor = 10 ** $decimals;
        $major = intdiv($this->minorUnits, $divisor);
        $minor = $this->minorUnits % $divisor;

        return sprintf('%s %d.%0' . $decimals . 'd', $this->currency->value, $major, $minor);
    }

    private function assertSameCurrency(self $other): void
    {
        if ($this->currency !== $other->currency) {
            throw new DomainException(sprintf(
                'Currency mismatch: cannot combine %s and %s.',
                $this->currency->value,
                $other->currency->value
            ));
        }
    }
}

enum DiscountKind: string
{
    case PercentageBps = 'percentage_bps';
    case FixedAmount   = 'fixed_amount';
}

final readonly class Discount
{
    private function __construct(
        public DiscountKind $kind,
        public ?int $basisPoints,
        public ?Money $fixedAmount
    ) {}

    /**
     * @param int $basisPoints 10000 = 100.00%, 1550 = 15.50%
     */
    public static function percentageBps(int $basisPoints): self
    {
        if ($basisPoints < 0 || $basisPoints > 10_000) {
            throw new InvalidArgumentException('basisPoints must be between 0 and 10000.');
        }
        return new self(DiscountKind::PercentageBps, $basisPoints, null);
    }

    public static function fixed(Money $amount): self
    {
        return new self(DiscountKind::FixedAmount, null, $amount);
    }

    public function applyTo(Money $subtotal): Money
    {
        // match uses strict === and guarantees every DiscountKind enum case is handled
        $discountAmount = match ($this->kind) {
            DiscountKind::PercentageBps => $this->computePercentageDiscount($subtotal, (int) $this->basisPoints),
            DiscountKind::FixedAmount   => $this->fixedAmount
                ?? throw new DomainException('Fixed discount missing amount.'),
        };

        return $subtotal->subtractClamped($discountAmount);
    }

    private function computePercentageDiscount(Money $subtotal, int $bps): Money
    {
        if ($bps === 0 || $subtotal->minorUnits === 0) {
            return new Money(0, $subtotal->currency);
        }
        if ($subtotal->minorUnits > intdiv(PHP_INT_MAX, $bps)) {
            throw new DomainException('Discount calculation overflow.');
        }

        // Exact integer numerator divided by 10,000 with Banker's rounding (half-to-even)
        $exactUnits = ($subtotal->minorUnits * $bps) / 10_000;
        $roundedMinor = (int) round($exactUnits, 0, PHP_ROUND_HALF_EVEN);

        return new Money($roundedMinor, $subtotal->currency);
    }
}
```

### Improvements Over Legacy PHP
1. **Zero float precision bugs**: All monetary values use integer minor units (`Money`) and basis points (`1550 = 15.50%`), including zero-decimal currencies like `JPY`.
2. **Impossible invalid states**: Cross-currency operations, out-of-range percentages, overflows, and negative totals are caught deterministically.
3. **Strict exhaustive dispatch**: Backed Enums + `match` eliminate loose `==` type-juggling and silent `switch` fallthrough bugs.""",
    ),
    CodingExample(
        id="php-006",
        domain="PHP",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["MySQL-PDO", "race-condition", "TOCTOU", "overselling", "deadlock-retry"],
        eval_split=True,
        user_prompt=(
            "During flash sales, our PHP + MySQL PDO checkout endpoint oversells limited-stock "
            "items (stock goes to -14) and intermittently crashes with MySQL deadlock errors "
            "(SQLSTATE 40001). Fix this checkout service so multi-item carts never oversell and "
            "never deadlock:\n\n"
            "```php\n"
            "foreach ($cartItems as $item) {\n"
            "  $row = $pdo->query('SELECT stock FROM products WHERE id=' . $item['id'])->fetch();\n"
            "  if ($row['stock'] < $item['qty']) throw new Exception('Out of stock');\n"
            "  $pdo->exec('UPDATE products SET stock = stock - ' . $item['qty'] . ' WHERE id=' . $item['id']);\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Diagnose ALL 5 Critical Bugs in the Flash-Sale Checkout Code:

- **Bug 1: Classic TOCTOU (Check-Then-Act) Race Condition -> Overselling to -14!**
  Two concurrent requests both `SELECT stock` -> both see `stock = 1` -> both pass `if ($row['stock'] < 1)` -> both execute `UPDATE stock = stock - 1` -> stock becomes `-1`! Under 15 concurrent users, stock drops to `-14`!
- **Bug 2: No Transaction Atomicity Across Multi-Item Carts!**
  If item #1 decrements stock and item #2 is out of stock, item #1's stock was ALREADY deducted and NEVER rolled back!
- **Bug 3: Multi-Item Cart Deadlocks (`SQLSTATE 40001` / MySQL errno 1213)!**
  Cart A buys `[Product 10, Product 20]`. Cart B buys `[Product 20, Product 10]`.
  If each cart locks rows in arbitrary cart order, Cart A locks 10 and waits for 20 while Cart B locks 20 and waits for 10 -> instant InnoDB deadlock!
  Fix:
  1. Aggregate duplicate product IDs in the cart (what if cart has `[{id: 5, qty: 2}, {id: 5, qty: 3}]`?! Merge into `{5 => 5}` first!).
  2. Sort product IDs in strict ascending order (`ksort($qtyByProductId, SORT_NUMERIC)`).
  3. Lock ALL required product rows in one deterministic `SELECT id, stock, price_cents FROM products WHERE id IN (?, ?, ...) ORDER BY id ASC FOR UPDATE`!
- **Bug 4: Critical SQL Injection Vulnerability!**
  Concatenating `$item['id']` and `$item['qty']` directly into `query()`/`exec()` allows full SQL injection (and negative `$item['qty'] = -100` would ADD stock and give free money!).
  Fix: Validate every `productId > 0` and `qty > 0` as strict integers, and use parameterized prepared statements exclusively!
- **Bug 5: Missing Deadlock Retry Loop & Database-Level `CHECK (stock >= 0)` / `UNSIGNED` Safety Net!**
  Even with lock ordering across checkout, another unrelated query could still cause a transient InnoDB deadlock (`SQLSTATE 40001` / driver error code `1213` or lock wait timeout `1205`). Wrap the transaction in a bounded retry loop with jittered `usleep` backoff, rolling back cleanly on every failure!

2. Double-Check Subtle Edge Cases:
- **Empty cart `[]`**: Reject immediately (`InvalidArgumentException`) before generating invalid `WHERE id IN ()` SQL!
- **Missing / deactivated product ID**: If `count($lockedRows) !== count($qtyByProductId)`, roll back and throw `ProductNotFoundException`!
- **PDO error code detection for InnoDB deadlock**:
  In `PDOException`, `$e->getCode()` is the SQLSTATE string (`'40001'`), and `$e->errorInfo[1]` is the MySQL numeric error code (`1213` = deadlock, `1205` = lock wait timeout). Checking `$e->getCode() === '40001' || in_array((int) ($e->errorInfo[1] ?? 0), [1213, 1205], true)` is rock-solid!
- **Atomic conditional UPDATE defense-in-depth**: Even inside the `FOR UPDATE` lock, `UPDATE products SET stock = stock - :qty WHERE id = :id AND stock >= :qty` and checking `$stmt->rowCount() === 1` guarantees stock can NEVER dip below zero!

3. Mental Dry-Run:
- Cart `[['id' => 20, 'qty' => 1], ['id' => 10, 'qty' => 2], ['id' => 20, 'qty' => 1]]`:
  - Normalized & sorted: `[10 => 2, 20 => 2]`.
  - Begins transaction -> locks rows `10` then `20` via `ORDER BY id ASC FOR UPDATE`.
  - Checks all stocks upfront -> if ANY item lacks stock, rolls back cleanly (zero partial deductions!) and throws `InsufficientStockException`.
  - Deducts each item, inserts `orders` + `order_items`, commits!
  - Concurrent buyer for `[20, 10]` ALSO sorts to `[10, 20]` -> waits cleanly on row `10` with ZERO deadlock!""",
        answer=r"""The flash-sale failures are caused by **5 compounding bugs**: a TOCTOU check-then-act race condition, lack of transaction atomicity across multi-item carts, inconsistent lock ordering causing `SQLSTATE 40001` deadlocks, SQL injection + negative-quantity manipulation, and no transient deadlock retry loop.

### Fixed Production PHP 8.3 Checkout Service
```php
<?php

declare(strict_types=1);

namespace App\Checkout;

use InvalidArgumentException;
use PDO;
use PDOException;
use RuntimeException;
use Throwable;

final class InsufficientStockException extends RuntimeException {}

final readonly class CheckoutService
{
    private const int MAX_DEADLOCK_RETRIES = 4;

    public function __construct(private PDO $pdo) {}

    /**
     * Atomically reserves inventory and creates an order for a multi-item cart.
     *
     * @param list<array{id: int, qty: int}> $cartItems
     * @return int Created order ID
     */
    public function checkout(int $userId, array $cartItems): int
    {
        if ($userId <= 0) {
            throw new InvalidArgumentException('Invalid userId.');
        }

        // 1. Validate, merge duplicate product lines, and sort deterministically by product_id ASC
        $qtyByProductId = [];
        foreach ($cartItems as $item) {
            $productId = (int) ($item['id'] ?? 0);
            $qty = (int) ($item['qty'] ?? 0);
            if ($productId <= 0 || $qty <= 0) {
                throw new InvalidArgumentException('Every cart item must have positive integer id and qty.');
            }
            $qtyByProductId[$productId] = ($qtyByProductId[$productId] ?? 0) + $qty;
        }

        if ($qtyByProductId === []) {
            throw new InvalidArgumentException('Cart cannot be empty.');
        }

        // Sorting guarantees every transaction locks product rows in identical PK order (prevents deadlocks)
        ksort($qtyByProductId, SORT_NUMERIC);
        $productIds = array_keys($qtyByProductId);

        for ($attempt = 0; $attempt <= self::MAX_DEADLOCK_RETRIES; $attempt++) {
            $this->pdo->beginTransaction();
            try {
                // 2. Lock all cart product rows upfront in ascending PK order
                $placeholders = implode(', ', array_fill(0, count($productIds), '?'));
                $lockStmt = $this->pdo->prepare(
                    "SELECT id, stock, price_cents
                     FROM products
                     WHERE id IN ({$placeholders})
                     ORDER BY id ASC
                     FOR UPDATE"
                );
                $lockStmt->execute($productIds);
                $lockedRows = $lockStmt->fetchAll(PDO::FETCH_ASSOC);

                if (count($lockedRows) !== count($productIds)) {
                    throw new RuntimeException('One or more products in the cart no longer exist.');
                }

                // 3. Validate stock for EVERY item before mutating any row
                $totalCents = 0;
                $pricesById = [];
                foreach ($lockedRows as $row) {
                    $pid = (int) $row['id'];
                    $available = (int) $row['stock'];
                    $requested = $qtyByProductId[$pid];

                    if ($available < $requested) {
                        throw new InsufficientStockException(
                            sprintf('Insufficient stock for product %d (available=%d, requested=%d).', $pid, $available, $requested)
                        );
                    }

                    $pricesById[$pid] = (int) $row['price_cents'];
                    $totalCents += $pricesById[$pid] * $requested;
                }

                // 4. Deduct inventory with a defense-in-depth stock >= :qty guard
                $deductStmt = $this->pdo->prepare(
                    'UPDATE products
                     SET stock = stock - :qty
                     WHERE id = :id AND stock >= :qty_check'
                );

                foreach ($qtyByProductId as $pid => $qty) {
                    $deductStmt->execute([
                        ':qty'       => $qty,
                        ':id'        => $pid,
                        ':qty_check' => $qty,
                    ]);
                    if ($deductStmt->rowCount() !== 1) {
                        throw new InsufficientStockException("Concurrent stock depletion for product {$pid}.");
                    }
                }

                // 5. Persist order and line items inside the same atomic transaction
                $orderStmt = $this->pdo->prepare(
                    'INSERT INTO orders (user_id, total_cents, status) VALUES (:uid, :total, :status)'
                );
                $orderStmt->execute([
                    ':uid'    => $userId,
                    ':total'  => $totalCents,
                    ':status' => 'CONFIRMED',
                ]);
                $orderId = (int) $this->pdo->lastInsertId();

                $itemStmt = $this->pdo->prepare(
                    'INSERT INTO order_items (order_id, product_id, quantity, unit_price_cents)
                     VALUES (:oid, :pid, :qty, :price)'
                );
                foreach ($qtyByProductId as $pid => $qty) {
                    $itemStmt->execute([
                        ':oid'   => $orderId,
                        ':pid'   => $pid,
                        ':qty'   => $qty,
                        ':price' => $pricesById[$pid],
                    ]);
                }

                $this->pdo->commit();
                return $orderId;
            } catch (PDOException $e) {
                if ($this->pdo->inTransaction()) {
                    $this->pdo->rollBack();
                }

                $mysqlErrNo = (int) ($e->errorInfo[1] ?? 0);
                $isTransientLockFailure = $e->getCode() === '40001' || in_array($mysqlErrNo, [1213, 1205], true);

                if ($isTransientLockFailure && $attempt < self::MAX_DEADLOCK_RETRIES) {
                    // Exponential jittered backoff in microseconds
                    $delayUs = random_int(15_000, 40_000 * (1 << $attempt));
                    usleep($delayUs);
                    continue;
                }

                throw $e;
            } catch (Throwable $e) {
                if ($this->pdo->inTransaction()) {
                    $this->pdo->rollBack();
                }
                throw $e;
            }
        }

        throw new RuntimeException('Checkout aborted after exhausting deadlock retries.');
    }
}
```

### Also Harden the Schema
Pair this code with `stock INT UNSIGNED NOT NULL` (or `CHECK (stock >= 0)`) on `products` so the database itself makes negative inventory physically impossible.""",
    ),
]
