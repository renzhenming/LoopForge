package runtime

import (
	"context"
	"crypto/sha256"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"syscall"

	"agentflow/internal/domain"
	"agentflow/internal/gitwork"
)

var repositoryCacheRoot atomic.Value

// fastCacheReady is set when LOOPFORGE_GIT_CACHE points at a private directory.
var fastCacheReady atomic.Bool

// SetRepositoryCacheRoot uses a private host temporary directory. The cache
// is outside the workspaces and inaccessible to their sandboxes. Namespacing by
// workspace root keeps repository IDs from different deployments separate.
// LOOPFORGE_GIT_CACHE moves that directory to FastCacheDir and turns on the
// per-user mirror for every sandbox driver.
func SetRepositoryCacheRoot(workspaceRoot string) error {
	repositoryCacheRoot.Store("")
	fastCacheReady.Store(false)
	if strings.TrimSpace(workspaceRoot) == "" {
		return nil
	}
	workspace, err := filepath.Abs(workspaceRoot)
	if err != nil {
		return err
	}
	scope := sha256.Sum256([]byte(workspace))
	scoped := fmt.Sprintf("%x", scope[:16])
	if gitwork.FastCacheEnabled() {
		parent, err := privateCacheParent(gitwork.FastCacheDir())
		if err != nil {
			log.Printf("git cache dir unavailable, using the private temporary cache: %v", err)
		} else {
			repositoryCacheRoot.Store(filepath.Join(parent, scoped))
			fastCacheReady.Store(true)
			return nil
		}
	}
	parent, err := privateCacheParent(fmt.Sprintf("/tmp/.loopforge-repository-cache-%d", os.Geteuid()))
	if err != nil {
		return err
	}
	repositoryCacheRoot.Store(filepath.Join(parent, scoped))
	if gitwork.FastCacheEnabled() {
		fastCacheReady.Store(true)
	}
	return nil
}

func privateCacheParent(parent string) (string, error) {
	if err := os.MkdirAll(parent, 0o700); err != nil {
		return "", err
	}
	info, err := os.Lstat(parent)
	if err != nil {
		return "", err
	}
	stat, ok := info.Sys().(*syscall.Stat_t)
	if !ok || int(stat.Uid) != os.Geteuid() || !info.IsDir() || info.Mode().Perm()&0o077 != 0 {
		return "", fmt.Errorf("repository cache directory must be private and owned by the running user")
	}
	return parent, nil
}

// repositoryCacheSeatbeltRoot is the fast-cache directory a native sandbox
// must not read. Empty when the switch is off; the temporary cache stays
// covered by its own path rule.
func repositoryCacheSeatbeltRoot() string {
	if !fastCacheReady.Load() {
		return ""
	}
	abs, err := filepath.Abs(gitwork.FastCacheDir())
	if err != nil || abs == "" || abs == string(filepath.Separator) {
		return ""
	}
	return abs
}

// RepositoryCacheRoot is the host path selected by SetRepositoryCacheRoot.
func RepositoryCacheRoot() string {
	root, _ := repositoryCacheRoot.Load().(string)
	return root
}

// NativeSandboxDriver reports whether driver is the OS process sandbox, whose
// workspaces see the host filesystem read-only.
func NativeSandboxDriver(driver string) bool {
	switch strings.TrimSpace(driver) {
	case domain.SandboxDriverNative, domain.SandboxDriverSeatbelt, domain.SandboxDriverBwrap:
		return true
	}
	return false
}

// WithRepositoryCacheFor lets host-side checkout preparation reuse a private
// cache. A checkout explicitly executed inside a workspace keeps that
// workspace's Git transport and network policy. When LOOPFORGE_GIT_CACHE is on,
// Docker workspaces share the same host mirror as native sandboxes.
func WithRepositoryCacheFor(ctx context.Context, driver string) context.Context {
	if RepositoryCacheRoot() == "" {
		return ctx
	}
	if gitwork.HasWorkspaceExecutor(ctx) {
		return ctx
	}
	driver = strings.TrimSpace(driver)
	if fastCacheReady.Load() {
		return gitwork.WithRepositoryCache(ctx, RepositoryCacheRoot())
	}
	if !NativeSandboxDriver(driver) && driver != domain.SandboxDriverDocker {
		return ctx
	}
	return gitwork.WithRepositoryCache(ctx, RepositoryCacheRoot())
}

// WithRepositoryCacheIn is WithRepositoryCacheFor the driver of sb.
func WithRepositoryCacheIn(ctx context.Context, sb Sandbox) context.Context {
	if sb == nil {
		return ctx
	}
	return WithRepositoryCacheFor(ctx, sandboxDriver(sb))
}
