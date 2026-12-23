package gitwork

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"log"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"agentflow/internal/procwatch"
)

const (
	envGitCache         = "LOOPFORGE_GIT_CACHE"
	envGitCacheDir      = "LOOPFORGE_GIT_CACHE_DIR"
	envGitCacheTimeout  = "LOOPFORGE_GIT_CACHE_FETCH_TIMEOUT_SECONDS"
	envGitCacheCooldown = "LOOPFORGE_GIT_CACHE_FETCH_COOLDOWN_SECONDS"
	envGitCacheMaxGB    = "LOOPFORGE_GIT_CACHE_MAX_GB"

	defaultGitCacheDir      = "/var/lib/loopforge/git-cache"
	defaultGitCacheTimeout  = 600 * time.Second
	defaultGitCacheCooldown = 30 * time.Second
	defaultGitCacheMaxGB    = 200
	cacheIdleBeforeGC       = 14 * 24 * time.Hour
	cacheMaintainEvery      = time.Hour
)

// FastCacheEnabled reports the git mirror cache switch. It is on unless
// LOOPFORGE_GIT_CACHE is 0 or false.
func FastCacheEnabled() bool {
	switch strings.TrimSpace(os.Getenv(envGitCache)) {
	case "0", "false", "FALSE", "False":
		return false
	default:
		return true
	}
}

// FastCacheDir is the host directory that holds per-user mirrors.
func FastCacheDir() string {
	if dir := strings.TrimSpace(os.Getenv(envGitCacheDir)); dir != "" {
		return dir
	}
	return defaultGitCacheDir
}

// FastCacheFetchTimeout bounds one mirror fetch when the caller did not set a
// clone timeout of its own.
func FastCacheFetchTimeout() time.Duration {
	return secondsEnv(envGitCacheTimeout, defaultGitCacheTimeout)
}

// FastCacheCooldown skips a fetch that finished inside this window.
func FastCacheCooldown() time.Duration {
	raw := strings.TrimSpace(os.Getenv(envGitCacheCooldown))
	if raw == "" {
		return defaultGitCacheCooldown
	}
	n, err := strconv.Atoi(raw)
	if err != nil || n < 0 {
		return defaultGitCacheCooldown
	}
	return time.Duration(n) * time.Second
}

// FastCacheMaxBytes is the disk cap for one cache root. Idle mirrors are
// removed after the cap is exceeded.
func FastCacheMaxBytes() int64 {
	n := defaultGitCacheMaxGB
	if raw := strings.TrimSpace(os.Getenv(envGitCacheMaxGB)); raw != "" {
		parsed, err := strconv.Atoi(raw)
		if err != nil || parsed <= 0 {
			parsed = defaultGitCacheMaxGB
		}
		n = parsed
	}
	return int64(n) << 30
}

func secondsEnv(key string, fallback time.Duration) time.Duration {
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	n, err := strconv.Atoi(raw)
	if err != nil || n <= 0 {
		return fallback
	}
	return time.Duration(n) * time.Second
}

type cacheUserKey struct{}

// WithCacheUser isolates a fast mirror under the platform user who owns the
// Git credentials. Zero is the bucket for a checkout with no responsible user.
func WithCacheUser(ctx context.Context, userID int64) context.Context {
	if userID < 0 {
		userID = 0
	}
	return context.WithValue(ctx, cacheUserKey{}, userID)
}

func cacheUserFrom(ctx context.Context) int64 {
	id, _ := ctx.Value(cacheUserKey{}).(int64)
	return id
}

// CacheResult is one repository's fast-cache outcome, ready for a checkout event.
type CacheResult struct {
	Hit        bool
	Miss       bool
	Fallback   bool
	FetchMs    int64
	FetchBytes int64
}

// CacheAttributes maps a result onto repository.checked_out attributes.
func CacheAttributes(result CacheResult) map[string]any {
	return map[string]any{
		"gitcache.hit":         result.Hit,
		"gitcache.miss":        result.Miss,
		"gitcache.fallback":    result.Fallback,
		"gitcache.fetch_ms":    result.FetchMs,
		"gitcache.fetch_bytes": result.FetchBytes,
	}
}

type cacheStatsKey struct{}

// CacheStats collects fast-cache results keyed by repository ID.
type CacheStats struct {
	mu      sync.Mutex
	repos   map[string]CacheResult
	offline map[string]bool
}

// WithCacheStats attaches a collector the checkout records into.
func WithCacheStats(ctx context.Context) (context.Context, *CacheStats) {
	stats := &CacheStats{repos: map[string]CacheResult{}}
	return context.WithValue(ctx, cacheStatsKey{}, stats), stats
}

// Result returns the recorded outcome for repositoryID.
func (s *CacheStats) Result(repositoryID string) (CacheResult, bool) {
	if s == nil || repositoryID == "" {
		return CacheResult{}, false
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	result, ok := s.repos[repositoryID]
	return result, ok
}

func cacheStatsFrom(ctx context.Context) *CacheStats {
	stats, _ := ctx.Value(cacheStatsKey{}).(*CacheStats)
	return stats
}

func markCacheOffline(ctx context.Context, repositoryID string) {
	if repositoryID == "" {
		return
	}
	stats := cacheStatsFrom(ctx)
	if stats == nil {
		return
	}
	stats.mu.Lock()
	if stats.offline == nil {
		stats.offline = map[string]bool{}
	}
	stats.offline[repositoryID] = true
	stats.mu.Unlock()
}

// CacheKeptOffline reports that this repository's mirror was served because
// its remote could not be compared. Another repository in the same checkout
// is unaffected.
func CacheKeptOffline(ctx context.Context, repositoryID string) bool {
	stats := cacheStatsFrom(ctx)
	if stats == nil || repositoryID == "" {
		return false
	}
	stats.mu.Lock()
	defer stats.mu.Unlock()
	return stats.offline[repositoryID]
}

// fastFetchWatch bounds only the mirror fetch. The caller's clone budget is
// left alone, so a large first mirror is not killed by the fetch timeout and
// then refused a full-clone fallback.
func fastFetchWatch(watch procwatch.Options) procwatch.Options {
	if !FastCacheEnabled() || watch.Timeout > 0 {
		return watch
	}
	watch.Timeout = FastCacheFetchTimeout()
	watch.TimeoutEnv = envGitCacheTimeout
	return watch
}

func noteCache(ctx context.Context, repositoryID string, update func(*CacheResult)) {
	if !FastCacheEnabled() || repositoryID == "" {
		return
	}
	stats := cacheStatsFrom(ctx)
	if stats == nil {
		return
	}
	stats.mu.Lock()
	defer stats.mu.Unlock()
	current := stats.repos[repositoryID]
	update(&current)
	stats.repos[repositoryID] = current
}

// NoteCacheFallback records that this repository left the mirror and cloned
// from the remote. Fetch timing already stored on the result is kept.
func NoteCacheFallback(ctx context.Context, repositoryID string) {
	noteCache(ctx, repositoryID, func(result *CacheResult) {
		result.Hit = false
		result.Miss = false
		result.Fallback = true
	})
}

type cacheRefresh struct {
	cold       bool
	fetchMs    int64
	fetchBytes int64
}

func noteFastResult(ctx context.Context, repositoryID string, meta cacheRefresh) {
	noteCache(ctx, repositoryID, func(result *CacheResult) {
		result.Hit = !meta.cold
		result.Miss = meta.cold
		result.Fallback = false
		result.FetchMs = meta.fetchMs
		result.FetchBytes = meta.fetchBytes
	})
}

// FastMirrorPath is <root>/u<user>/<host>/<repo>.git. Credentials and userinfo
// never appear in the path. An empty result means the URL cannot be a directory.
func FastMirrorPath(root string, userID int64, remote string) string {
	if strings.TrimSpace(root) == "" || userID < 0 {
		return ""
	}
	host, rel, ok := mirrorKey(remote)
	if !ok {
		return ""
	}
	user := fmt.Sprintf("u%d", userID)
	full := filepath.Join(root, user, host, filepath.FromSlash(rel))
	stayed, err := filepath.Rel(filepath.Clean(root), full)
	if err != nil || stayed == ".." || strings.HasPrefix(stayed, ".."+string(filepath.Separator)) {
		return ""
	}
	return full
}

func mirrorKey(remote string) (host, rel string, ok bool) {
	remote = strings.TrimSpace(remote)
	if err := ValidateRemoteURL(remote, true); err != nil {
		return "", "", false
	}
	if strings.Contains(remote, "://") {
		parsed, err := url.Parse(remote)
		if err != nil {
			return "", "", false
		}
		if parsed.Scheme == "file" {
			sum := sha256.Sum256([]byte(filepath.Clean(parsed.Path)))
			return "local", hex.EncodeToString(sum[:16]) + ".git", true
		}
		if parsed.Hostname() == "" {
			return "", "", false
		}
		host = parsed.Hostname()
		if port := parsed.Port(); port != "" {
			host += "_" + port
		}
		rel = strings.TrimPrefix(parsed.Path, "/")
	} else if scp, found := scpHost(remote); found {
		host = scp
		rel = remote[strings.Index(remote, ":")+1:]
		if strings.HasPrefix(remote, "[") {
			if end := strings.Index(remote, "]:"); end >= 0 {
				rel = remote[end+2:]
			}
		}
	} else {
		sum := sha256.Sum256([]byte(filepath.Clean(remote)))
		return "local", hex.EncodeToString(sum[:16]) + ".git", true
	}
	rel = strings.Trim(rel, "/")
	if rel == "" {
		return "", "", false
	}
	if !strings.HasSuffix(rel, ".git") {
		rel += ".git"
	}
	if !safeMirrorHost(host) || !safeMirrorRel(rel) {
		return "", "", false
	}
	return host, rel, true
}

func safeMirrorHost(host string) bool {
	return host != "" && host != "." && host != ".." && !strings.Contains(host, "/") && !strings.Contains(host, "\\")
}

func safeMirrorRel(rel string) bool {
	if rel == "" || strings.HasPrefix(rel, "/") {
		return false
	}
	for _, segment := range strings.Split(rel, "/") {
		if segment == "" || segment == "." || segment == ".." || strings.Contains(segment, "\\") {
			return false
		}
	}
	return true
}

func bareRepository(ctx context.Context, dir string) (bool, error) {
	if err := ctx.Err(); err != nil {
		return false, err
	}
	out, err := localGitOutput(ctx, "--git-dir", dir, "rev-parse", "--is-bare-repository")
	if err != nil {
		if ctx.Err() != nil {
			return false, ctx.Err()
		}
		return false, nil
	}
	return out == "true", nil
}

func finishFastCheckout(ctx context.Context, workspace, remote, branch, repositoryID string, watch procwatch.Options) error {
	if !FastCacheEnabled() {
		return nil
	}
	local, ok := RevParse(ctx, workspace, "HEAD")
	if !ok {
		return fmt.Errorf("git cache checkout has no HEAD")
	}
	advertised, err := Watch(ctx, workspace, fastFetchWatch(watch), "-C", workspace, "ls-remote", "--", remote, "refs/heads/"+branch)
	if err != nil {
		if procwatch.Stopped(err) || ctx.Err() != nil {
			return err
		}
		log.Printf("warn: git cache cannot compare %s with the remote, keeping the cached checkout: %v", branch, err)
		markCacheOffline(ctx, repositoryID)
		return nil
	}
	remoteSHA := remoteHeadSHA(advertised, branch)
	if remoteSHA == "" {
		return fmt.Errorf("git cache remote has no refs/heads/%s", branch)
	}
	if remoteSHA != local {
		return fmt.Errorf("git cache %s is %s, remote is %s", branch, local, remoteSHA)
	}
	return nil
}

func remoteHeadSHA(output, branch string) string {
	want := "refs/heads/" + branch
	for _, line := range strings.Split(output, "\n") {
		sha, ref, ok := strings.Cut(strings.TrimSpace(line), "\t")
		if ok && ref == want && sha != "" {
			return sha
		}
	}
	return ""
}

func packBytes(ctx context.Context, dir string) int64 {
	out, err := localGitOutput(ctx, "--git-dir", dir, "count-objects", "-v")
	if err != nil {
		return 0
	}
	for _, line := range strings.Split(out, "\n") {
		key, value, ok := strings.Cut(line, ":")
		if !ok || strings.TrimSpace(key) != "size-pack" {
			continue
		}
		n, err := strconv.ParseInt(strings.TrimSpace(value), 10, 64)
		if err != nil || n < 0 {
			return 0
		}
		return n * 1024
	}
	return 0
}

func fetchedMeta(ctx context.Context, dir string, before int64, started time.Time) cacheRefresh {
	meta := cacheRefresh{fetchMs: time.Since(started).Milliseconds()}
	if !FastCacheEnabled() {
		return meta
	}
	if after := packBytes(ctx, dir); after > before {
		meta.fetchBytes = after - before
	}
	touchFetchStamp(dir)
	touchAccess(dir)
	return meta
}

func fetchStamp(dir string) string  { return dir + ".fetched" }
func accessStamp(dir string) string { return dir + ".accessed" }

func touchFetchStamp(dir string) { touchStamp(fetchStamp(dir)) }
func touchAccess(dir string)     { touchStamp(accessStamp(dir)) }

func touchStamp(path string) {
	if err := os.WriteFile(path, nil, 0o600); err != nil {
		now := time.Now()
		_ = os.Chtimes(path, now, now)
	}
}

func fetchIsFresh(dir string) bool {
	cooldown := FastCacheCooldown()
	if cooldown <= 0 {
		return false
	}
	info, err := os.Stat(fetchStamp(dir))
	if err != nil {
		return false
	}
	return time.Since(info.ModTime()) < cooldown
}

var cacheMaintainMu sync.Mutex

func maybeMaintainFastCache(root, keep string) {
	if strings.TrimSpace(root) == "" || !FastCacheEnabled() {
		return
	}
	cacheMaintainMu.Lock()
	stamp := filepath.Join(root, ".maintain")
	if info, err := os.Stat(stamp); err == nil && time.Since(info.ModTime()) < cacheMaintainEvery {
		cacheMaintainMu.Unlock()
		return
	}
	_ = os.MkdirAll(root, 0o700)
	touchStamp(stamp)
	cacheMaintainMu.Unlock()
	go maintainMirrors(root, keep)
}

func maintainMirrors(root, keep string) {
	type mirror struct {
		path string
		used time.Time
		size int64
	}
	var mirrors []mirror
	var total int64
	_ = filepath.WalkDir(root, func(path string, entry fs.DirEntry, err error) error {
		if err != nil || !entry.IsDir() {
			return nil
		}
		if !strings.HasSuffix(entry.Name(), ".git") {
			return nil
		}
		if _, statErr := os.Stat(filepath.Join(path, "HEAD")); statErr != nil {
			return nil
		}
		used := mirrorUsed(path)
		if path != keep && time.Since(used) > cacheIdleBeforeGC {
			gcMirror(path)
		}
		size := dirSize(path)
		total += size
		mirrors = append(mirrors, mirror{path: path, used: used, size: size})
		return filepath.SkipDir
	})
	maxBytes := FastCacheMaxBytes()
	if total <= maxBytes {
		return
	}
	sort.Slice(mirrors, func(i, j int) bool { return mirrors[i].used.Before(mirrors[j].used) })
	for _, item := range mirrors {
		if total <= maxBytes || item.path == keep {
			continue
		}
		if !deleteMirror(item.path) {
			continue
		}
		total -= item.size
	}
}

func mirrorUsed(dir string) time.Time {
	if info, err := os.Stat(accessStamp(dir)); err == nil {
		return info.ModTime()
	}
	info, err := os.Stat(dir)
	if err != nil {
		return time.Time{}
	}
	return info.ModTime()
}

func gcMirror(dir string) {
	unlock, ok := lockMirror(dir)
	if !ok {
		return
	}
	defer unlock()
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	_ = localGit(ctx, "--git-dir", dir, "gc", "--prune=now")
}

func deleteMirror(dir string) bool {
	unlock, ok := lockMirror(dir)
	if !ok {
		return false
	}
	defer unlock()
	if err := os.RemoveAll(dir); err != nil {
		return false
	}
	_ = os.Remove(fetchStamp(dir))
	_ = os.Remove(accessStamp(dir))
	return true
}

func lockMirror(dir string) (func(), bool) {
	file, err := os.OpenFile(dir+".lock", os.O_CREATE|os.O_RDWR, 0o600)
	if err != nil {
		return nil, false
	}
	if err := syscall.Flock(int(file.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		_ = file.Close()
		return nil, false
	}
	return func() {
		_ = syscall.Flock(int(file.Fd()), syscall.LOCK_UN)
		_ = file.Close()
	}, true
}

func dirSize(root string) int64 {
	var total int64
	_ = filepath.WalkDir(root, func(path string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() {
			return nil
		}
		info, err := entry.Info()
		if err == nil {
			total += info.Size()
		}
		return nil
	})
	return total
}