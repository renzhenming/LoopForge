package gitwork

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"agentflow/internal/procwatch"
)

func enableFastCache(t *testing.T, cooldownSeconds string) {
	t.Helper()
	t.Setenv("LOOPFORGE_GIT_CACHE", "1")
	t.Setenv("LOOPFORGE_GIT_CACHE_FETCH_TIMEOUT_SECONDS", "30")
	if cooldownSeconds != "" {
		t.Setenv("LOOPFORGE_GIT_CACHE_FETCH_COOLDOWN_SECONDS", cooldownSeconds)
	}
}

func TestFastMirrorPathKeys(t *testing.T) {
	root := t.TempDir()
	https := FastMirrorPath(root, 7, "https://git.example.com/team/web.git")
	scp := FastMirrorPath(root, 7, "git@git.example.com:team/web.git")
	if https == "" || https != scp {
		t.Fatalf("https and ssh keys differ: %q %q", https, scp)
	}
	if !strings.HasSuffix(https, filepath.Join("u7", "git.example.com", "team", "web.git")) {
		t.Fatalf("mirror path = %q", https)
	}
	withPort := FastMirrorPath(root, 7, "ssh://git@git.example.com:2222/team/web.git")
	if withPort == https || !strings.Contains(withPort, "git.example.com_2222") {
		t.Fatalf("port key = %q", withPort)
	}
	otherHost := FastMirrorPath(root, 7, "https://other.example.com/team/web.git")
	if otherHost == https {
		t.Fatal("same repository name on two hosts share a mirror")
	}
	otherUser := FastMirrorPath(root, 8, "https://git.example.com/team/web.git")
	if otherUser == https || !strings.Contains(otherUser, "u8") {
		t.Fatalf("user key = %q", otherUser)
	}
	secret := FastMirrorPath(root, 7, "https://user:secret@git.example.com/team/web.git")
	if secret != https || strings.Contains(secret, "secret") || strings.Contains(secret, "user:") {
		t.Fatalf("credentials leaked into %q", secret)
	}
	for _, raw := range []string{"https://git.example.com/../../etc/passwd", "https://git.example.com/team/../../web.git", ""} {
		if got := FastMirrorPath(root, 7, raw); got != "" {
			t.Fatalf("%q accepted as %q", raw, got)
		}
	}
}

func TestFastCacheColdMissThenHotHit(t *testing.T) {
	enableFastCache(t, "3600")
	origin := t.TempDir()
	cacheTestGit(t, origin, "init", "-q", "-b", "main")
	head := cacheTestCommit(t, origin, "a.txt")
	remote := "file://" + origin
	root := t.TempDir()
	ctx, stats := WithCacheStats(WithCacheUser(context.Background(), 4))

	first := t.TempDir()
	if err := CloneFromRepositoryCache(ctx, root, "service", remote, "main", first, true, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	miss, ok := stats.Result("service")
	if !ok || !miss.Miss || miss.Hit || miss.Fallback {
		t.Fatalf("cold result = %+v ok=%v", miss, ok)
	}
	if got := cacheTestGit(t, first, "rev-parse", "HEAD"); got != head {
		t.Fatalf("cold HEAD = %s, want %s", got, head)
	}
	mirror := FastMirrorPath(root, 4, remote)
	if _, err := os.Stat(mirror); err != nil {
		t.Fatalf("mirror missing: %v", err)
	}

	second := t.TempDir()
	if err := CloneFromRepositoryCache(ctx, root, "service", remote, "main", second, true, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	hit, ok := stats.Result("service")
	if !ok || !hit.Hit || hit.Miss || hit.FetchMs != 0 {
		t.Fatalf("hot result = %+v ok=%v", hit, ok)
	}
	if got := cacheTestGit(t, second, "rev-parse", "HEAD"); got != head {
		t.Fatalf("hot HEAD = %s, want %s", got, head)
	}
}

func TestFastCacheStaleBaseFallsBackToTheCaller(t *testing.T) {
	enableFastCache(t, "3600")
	origin := t.TempDir()
	cacheTestGit(t, origin, "init", "-q", "-b", "main")
	cacheTestCommit(t, origin, "a.txt")
	remote := "file://" + origin
	root := t.TempDir()
	ctx := WithCacheUser(context.Background(), 5)
	if err := CloneFromRepositoryCache(ctx, root, "service", remote, "main", t.TempDir(), false, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	cacheTestCommit(t, origin, "b.txt")
	workspace := t.TempDir()
	err := CloneFromRepositoryCache(ctx, root, "service", remote, "main", workspace, false, procwatch.Options{})
	if err == nil || !strings.Contains(err.Error(), "remote is") {
		t.Fatalf("stale mirror error = %v", err)
	}
	entries, readErr := os.ReadDir(workspace)
	if readErr != nil || len(entries) != 0 {
		t.Fatalf("failed cache checkout left %v (%v)", entries, readErr)
	}
}

func TestFastCacheKeepsTheMirrorWhenTheRemoteIsUnreachable(t *testing.T) {
	enableFastCache(t, "0")
	origin := t.TempDir()
	cacheTestGit(t, origin, "init", "-q", "-b", "main")
	head := cacheTestCommit(t, origin, "a.txt")
	remote := "file://" + origin
	root := t.TempDir()
	ctx := WithCacheUser(context.Background(), 6)
	if err := CloneFromRepositoryCache(ctx, root, "service", remote, "main", t.TempDir(), false, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	if err := os.Rename(origin, origin+"-gone"); err != nil {
		t.Fatal(err)
	}
	workspace := t.TempDir()
	if err := CloneFromRepositoryCache(ctx, root, "service", remote, "main", workspace, false, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	if got := cacheTestGit(t, workspace, "rev-parse", "HEAD"); got != head {
		t.Fatalf("unreachable HEAD = %s, want cached %s", got, head)
	}
}

func TestFastCacheUsersDoNotShareAMirror(t *testing.T) {
	enableFastCache(t, "3600")
	origin := t.TempDir()
	cacheTestGit(t, origin, "init", "-q", "-b", "main")
	cacheTestCommit(t, origin, "a.txt")
	remote := "file://" + origin
	root := t.TempDir()
	if err := CloneFromRepositoryCache(WithCacheUser(context.Background(), 1), root, "service", remote, "main", t.TempDir(), false, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	other := FastMirrorPath(root, 2, remote)
	if _, err := os.Stat(other); !os.IsNotExist(err) {
		t.Fatalf("user 2 mirror appeared with user 1's clone: %v", err)
	}
	if err := CloneFromRepositoryCache(WithCacheUser(context.Background(), 2), root, "service", remote, "main", t.TempDir(), false, procwatch.Options{}); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(other); err != nil {
		t.Fatalf("user 2 mirror missing: %v", err)
	}
}

func TestFastCacheConcurrentClonesStayReadable(t *testing.T) {
	enableFastCache(t, "3600")
	origin := t.TempDir()
	cacheTestGit(t, origin, "init", "-q", "-b", "main")
	head := cacheTestCommit(t, origin, "a.txt")
	remote := "file://" + origin
	root := t.TempDir()
	ctx := WithCacheUser(context.Background(), 9)
	workspaces := []string{t.TempDir(), t.TempDir()}
	var wg sync.WaitGroup
	errs := make([]error, len(workspaces))
	for i := range workspaces {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			errs[i] = CloneFromRepositoryCache(ctx, root, "service", remote, "main", workspaces[i], false, procwatch.Options{})
		}(i)
	}
	wg.Wait()
	for i, err := range errs {
		if err != nil {
			t.Fatalf("clone %d: %v", i, err)
		}
		if got := cacheTestGit(t, workspaces[i], "rev-parse", "HEAD"); got != head {
			t.Fatalf("clone %d HEAD = %s", i, got)
		}
		cacheTestGit(t, workspaces[i], "fsck", "--full")
	}
}

func TestCacheKeptOfflineStartsClear(t *testing.T) {
	t.Setenv("LOOPFORGE_GIT_CACHE", "1")
	ctx, _ := WithCacheStats(context.Background())
	if CacheKeptOffline(ctx, "service") {
		t.Fatal("offline before a failed remote compare")
	}
	markCacheOffline(ctx, "service")
	if !CacheKeptOffline(ctx, "service") || CacheKeptOffline(ctx, "other") {
		t.Fatal("offline flag leaked across repositories")
	}
}

func TestNoteCacheFallbackClearsTheHit(t *testing.T) {
	t.Setenv("LOOPFORGE_GIT_CACHE", "1")
	ctx, stats := WithCacheStats(context.Background())
	noteFastResult(ctx, "service", cacheRefresh{})
	NoteCacheFallback(ctx, "service")
	got, ok := stats.Result("service")
	if !ok || got.Hit || got.Miss || !got.Fallback {
		t.Fatalf("fallback result = %+v ok=%v", got, ok)
	}
}
