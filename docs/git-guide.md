# Saving and restoring DeltaText with local Git

Git keeps named checkpoints of your project. A checkpoint is called a commit.
It stays on this computer unless you deliberately copy or publish it elsewhere.
This project has no online remote configured, and nothing was published.

This `DeltaText` folder is a checkout of the local repository. Its hidden `.git`
file points to shared Git history. The first checkpoint is `0b8f404`, named `Initial DeltaText 0.1 foundation`.
It contains the working project before the review tests and report were added.

## Open the right folder

In PowerShell:

```powershell
Set-Location -LiteralPath '<local-project-path>
git status
```

`git status` tells you which files have changed since the last checkpoint.
"Working tree clean" means all tracked changes are saved in the current commit.

The Studio 0.2 work is on `codex/intelligent-studio` in this separate checkout.
The website checkout is separate. Run `git branch --show-current` to see which
line of work you are editing before saving a checkpoint.

The finished Studio 0.2 checkpoint also has the readable tag `studio-v0.2.0`.
To inspect that version later, first commit current work, then use
`git switch -c inspect-studio studio-v0.2.0`. Return with
`git switch codex/intelligent-studio` after saving any changes on the inspection
branch. This opens a saved version locally and does not publish it.

## Save a checkpoint

After making changes, run:

```powershell
git status
git diff
git add --all
git commit -m "Describe what I changed"
```

`git diff` shows changes to files Git already knows about. `git status` also
lists new files. `git add --all` selects new, changed, and deleted files for the
checkpoint. `git commit` saves that selection with your message.

Choose a message such as `Add a health example` or `Fix decimal rounding`.
You can make as many checkpoints as you want. These commands do not publish
anything online.

Files in `.gitignore` are deliberately excluded: Python caches, virtual
environments, build output, local `.env` secrets, and the generated
`examples/database.txt`. Git does not back up ignored or uncommitted files.
Your `.dt` programs remain eligible to be saved. `.gitattributes` preserves
their exact line endings because a newline inside a text literal is data.

## See your checkpoints

```powershell
git log --oneline
```

Each line begins with a short identifier, followed by your message. For
example, `0b8f404` identifies the initial checkpoint. Replace example identifiers
below with the one you want from your own log.

## Safely open a previous version

First save your current work with the checkpoint commands above. Then:

```powershell
git switch -c inspect-initial 0b8f404
```

This opens the initial project on a new branch called `inspect-initial`. A
branch is a separate line of work. Your current Studio work remains on
`codex/intelligent-studio`.
You can run the old program and inspect its files without deleting later
checkpoints. This restores the files recorded by Git; ignored files are not
restored or removed.

Return to your latest saved work with:

```powershell
git switch codex/intelligent-studio
```

If you make changes while inspecting the old version, save them as a checkpoint
on that branch before switching back. If you already created `inspect-initial`,
use `git switch inspect-initial`, or choose a different new branch name.

## Restore one file while keeping the rest of your work

Save your current changes first. To replace just the runtime file with its
initial version:

```powershell
git restore --source 0b8f404 -- deltatext/runtime.py
git diff
```

This replaces that file's current contents. It does not make a checkpoint by
itself. Review the change, run the tests, and save the restoration:

```powershell
git add --all
git commit -m "Restore runtime from the initial checkpoint"
```

The checkpoint you made before restoring still contains your newer file, so
you can recover it using the same steps and that checkpoint's identifier.

## Check the project

```powershell
python -m unittest discover -s tests -v
python -m unittest discover -s review_tests -v
```

The first command runs the original project tests. The review suite currently
includes four deliberately failing regression tests: they reproduce bugs that
have been reported but not yet fixed. See `docs/code-review.md` before
interpreting those failures as a mistake in your setup.

Git is local version history, not a separate backup drive. This checkout uses
a Git worktree: its `.git` is a pointer to shared local history, so copying this
folder alone does not back up that history. After committing your changes, run
`git bundle create DeltaText-history.bundle --all`, then copy that bundle and
your source files to another drive. The bundle stores committed history; it
does not include ignored or unsaved files. Nothing is published online.
