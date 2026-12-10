package workspaceapi

import (
	"context"
	"errors"
	"log/slog"
	"os"

	"go.kenn.io/forge/internal/db"
	"go.kenn.io/kwt/worktree"
)

// registerWorktreeAtPath uses a marker in the linked worktree's Git admin
// directory to keep a moved checkout attached to its Forge ID. A new
// checkout of the same branch has a new admin directory and no marker.
func (s *Handler) registerWorktreeAtPath(ctx context.Context, in db.CreateProjectWorktreeInput) (*db.ProjectWorktree, error) {
	project, err := s.db.GetProjectByID(ctx, in.ProjectID)
	if err != nil {
		return nil, err
	}
	if s.repositoryWorktrees == nil {
		return s.db.CreateProjectWorktree(ctx, in)
	}
	repo, err := s.openProjectWorktrees(ctx, project.LocalPath)
	if err != nil {
		return s.db.CreateProjectWorktree(ctx, in)
	}

	var row *db.ProjectWorktree
	err = repo.WithLock(ctx, func(scope *worktree.Scope) error {
		registration, probeErr := scope.InspectRegistration(ctx, in.Path)
		if probeErr != nil || !registration.Live {
			row, err = s.db.CreateProjectWorktree(ctx, in)
			return err
		}
		rows, err := s.db.ListProjectWorktrees(ctx, in.ProjectID)
		if err != nil {
			return err
		}
		var moved *db.ProjectWorktree
		for i := range rows {
			candidate := &rows[i]
			if candidate.Path == in.Path || candidate.Branch != in.Branch {
				continue
			}
			_, statErr := os.Lstat(candidate.Path)
			if !errors.Is(statErr, os.ErrNotExist) {
				continue
			}
			marker := projectWorktreeIdentity(candidate.ID)
			value, err := scope.ReadIdentity(ctx, in.Path, marker.FileName)
			if errors.Is(err, worktree.ErrWorktreeGenerationNotFound) {
				continue
			}
			if err != nil {
				return err
			}
			if value != marker.Value {
				continue
			}
			if moved != nil {
				return db.ErrWorktreePathTaken
			}
			moved = candidate
		}
		if moved != nil {
			row, err = s.db.UpdateProjectWorktreePath(ctx, *moved, in.Path)
			return err
		}

		// A path-only row may describe a checkout that has already been
		// replaced. Never give an existing row's identity to an unchecked
		// replacement just because it now occupies the old path.
		_, lookupErr := s.db.GetProjectWorktreeByPath(ctx, in.Path)
		if lookupErr != nil && !errors.Is(lookupErr, db.ErrProjectNotFound) {
			return lookupErr
		}
		row, err = s.db.CreateProjectWorktree(ctx, in)
		if err != nil || lookupErr == nil {
			return err
		}
		if _, err := scope.EnsureIdentity(ctx, in.Path, projectWorktreeIdentity(row.ID)); err != nil {
			slog.Warn("could not record identity for project worktree moves", "worktree_id", row.ID, "error", err)
		}
		return nil
	})
	return row, err
}

func projectWorktreeIdentity(worktreeID string) worktree.IdentityPolicy {
	return worktree.IdentityPolicy{FileName: "forge-project-" + worktreeID, Value: worktreeID}
}
