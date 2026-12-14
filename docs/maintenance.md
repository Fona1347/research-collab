# Maintenance and deployment

## One source per Skill

Edit skills/<skill-name>, not an installation or a ZIP. Keep shared collection
tooling outside the packages. Retain each component's established tests and
contracts; versions are independent, with pending collection changes under Unreleased.

The collection CLI requires Python 3.11+. validate checks package identity,
required files and Markdown links; it is not a claim of scientific correctness.
scripts/validate.py runs existing component suites and reports every step and log.
Use --component to rerun only an affected group. It never downloads dependencies.

## Versioning and releases

The latest `## vX.Y.Z - YYYY-MM-DD` heading in the root changelog identifies
the collection release. Keep daily changes under Unreleased. Each Skill has
its own version. Evidence and figure schemas follow their own contracts.

1. Find the Skill's `source` and `changelog` in [versions.json](../versions.json).
   For a functional change, bump that source and record the change in the log.
   Match runtime and package declarations. For a documentation-only Skill
   without a native version, use the newest version heading in
   `docs/components/<name>/CHANGELOG.md`. Use newest first except for the
   existing oldest-first pi-card log. A title such as V2.5 represents 2.5.0.
2. Use X.Y.Z with an optional prerelease suffix. Bump the patch for compatible
   fixes, the minor for compatible features and the major for breaking changes.
   Explain migration steps for discontinued entry points, including 0.x changes.
   Keep compatibility notes and schema changes explicit.
3. Run `python scripts/versions.py --write` and inspect the index and table.
   Only the version column is generated in [compatibility.md](compatibility.md).
   Add a row and a component log for a new Skill. Run `python scripts/versions.py`
   for a read-only check. The collection CI also runs this check and drift tests.
4. Cut a collection release when ready. Compatible fixes use a patch, new
   Skills or capabilities use a minor, and breaking collection-wide changes
   use a major. Move pending items under the new root heading, add
   `docs/releases/vX.Y.Z.md`, update both README release links, regenerate,
   and follow the [PR workflow](#pull-request-workflow).
5. From a clean merged main, run `python scripts/release.py .local/release-X.Y.Z`.
   Check the full and individual archives, install into an empty staging location,
   then tag that exact commit as `vX.Y.Z` and publish the verified assets with
   the release notes. Download to a fresh directory and run
   `python scripts/release.py --verify .local/download-X.Y.Z` at that commit.
   The builder never creates tags or uploads files. Never reuse an existing tag.

An ordinary main build can include unreleased changes. Compare its commit and
tree hashes with the tagged snapshot before treating it as a release. The
version index records component versions, paths and managed tree hashes.
The ZIP manifest adds the actual commit. Local receipts and the legacy ZIP
reader remain compatible. No component tag is required.

## Build

package supports repeated --skill or all components by default. --output must name
a ZIP. Existing identical output is reusable; different output is never overwritten.
--dry-run writes nothing. ZIP entries are reproducible for the same source revision,
include per-Skill licenses, and are verified against manifest.json before publication.
Local settings, caches and private Mapper profiles are excluded.

Every Skill has an explicit distribution.json file list. Review new runtime resources
before adding them; unlisted source files and missing listed files block publication.
Do not auto-populate it from a directory containing private notes. The inventory
itself is included automatically. File filters are not a content/secret scanner;
inspect the diff and package before publishing.

## Adopt an existing installation

First compare current source and installed files. Preserve meaningful local changes
in the canonical source or leave that component blocked. A reviewed --baseline file
has this shape (real absolute paths and hashes belong in ignored local storage):

    {
      "paper-deep-reading": {
        "path": "<absolute-skills-directory>/paper-deep-reading",
        "files": {"SKILL.md": "<sha256-of-reviewed-installed-file>"}
      }
    }

Include every existing file that the package will replace. The installer binds this
baseline to the exact target and rechecks hashes before writing. A stale baseline
cannot authorize a later edit. Do not create a baseline merely to bypass an unknown
difference. The nine-component migration keeps a complete original inventory and
installation backups in ignored .local/migration.

Use install --skills-root PATH --baseline FILE --dry-run, review its changes, then
run the same command without --dry-run. Backups default to .local/install-backups;
--backup-root can select another explicit directory outside the target.

Subsequent updates use .research-collab-install.json. It records the source revision,
managed paths and hashes. Source-snapshot or working-tree labels are explicit when
a clean committed source is unavailable. Unknown files and config/local.json remain
unmanaged. Only previously managed, unchanged obsolete files can be removed.

## Recovery

A write failure restores changed files and the previous receipt automatically.
Successful updates report the exact backup directory. To revert a successful update:

    python scripts/skills.py restore --backup <reported-backup-directory> --skills-root <original-skills-directory> --dry-run
    python scripts/skills.py restore --backup <reported-backup-directory> --skills-root <original-skills-directory>

Restoration binds the backup to the explicitly named original target and verifies
manifest file closure, backup hashes and receipt ownership before writing. It refuses
to overwrite edits made after the recorded installation. Legitimate older backups
remain usable; the new target argument is required for them too.
check compares managed files and the receipt to the current source, leaving unknown
files alone. It does not claim that external services or scientific results work.

## Runtime settings

The optional lookup MinerU adapter reads config/local.json (or its documented
environment overrides) for the existing Python executable and wrapper script.
The experimental acquisition Skill reads its own config/local.json for tools_root
and protected_root. Copy the component's local.example.json deliberately and use
absolute paths. Do not put API keys or passwords in these files.

Publishing preserves these files; it does not write global environment variables,
install packages, register servers, alter user-level junctions or update plugins.

## Tests and local history

By default the Mapper suite creates synthetic legacy inputs. It does not discover
history by walking to an ancestor AGENTS.md. Set MAPPER_LEGACY_WORKSPACE to an
explicit local material root containing legacy-runs/<run-id>/ to exercise the
original historical assertions and hash checks. The two fixture IDs are listed in
the Mapper baseline. Prepare unchanged local copies under that layout; keep their
original locations and the copies outside public commits. History-specific cases
are skipped when those inputs are not supplied;
other compatibility checks use the synthetic fixtures. Keep --output-dir inside
the explicit workspace when exercising local history, in a separate test directory.
Logs distinguish synthetic coverage from actual historical verification.

Sci-Plot tests must use the package's src tree with the selected interpreter, not an
editable installation from an archived project. The full acquisition runtime smoke
uses configured external executables only for --help and guards; live retrieval is
not part of validation. Its portable guard tests use fake local executables.

## Migration and releases

Old repositories retain their history, stashes and uncommitted changes. Migration
pointer files identify this repository as the future development location.

### Pull request workflow

1. Start a short-lived task branch from an up-to-date main. Run the affected
   offline checks and review the staged diff for unintended or private files.
2. Commit the reviewed changes, push the task branch and open a pull request
   against main. Include the user-visible impact, test results and any skips.
3. Wait for CI on the latest PR commit to pass, including both Ubuntu and Windows.
   Resolve review feedback and conflicts. After any new push, verify the new
   commit again before using Squash and merge.
4. Confirm the merge on GitHub, then switch to main and fast-forward from
   origin/main. Verify the merge is present locally. Remove the remote and local
   task branches only if they still point to the reviewed commit and contain
   no additional work. Preserve unrelated changes and branches.

Publishing a GitHub Release is a separate decision.

## Coverage and limits

See [compatibility](compatibility.md) for component groups, runtime requirements,
legacy behavior and CI scope. The default runner includes Quick and Presentation
behavioral tests and same-repository canonical API integration. The
[semantic cases](evaluation/README.md) require an independent answer and rubric
review; mechanical checks never certify scientific claims or live services.
