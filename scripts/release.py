"""Build and verify release assets from a clean, committed checkout. Never uploads."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

if __package__:
    from . import skills, versions
else:
    import skills
    import versions


def verify(directory, data, revision):
    label = f"research-collab-v{data['version']}"
    bundles = {f"{label}-all-skills.zip": sorted(data["skills"])}
    bundles.update({f"{name}-{label}.zip": [name] for name in data["skills"]})
    files = set(bundles) | {"versions.json"}
    if {p.name for p in directory.iterdir()} != files | {"SHA256SUMS.txt"}:
        raise ValueError("Incomplete or unexpected release assets")
    if (directory / "versions.json").read_bytes() != skills.json_bytes(data):
        raise ValueError("Release version index differs from source")
    expected = "".join(f"{skills.digest((directory / name).read_bytes())}  {name}\n"
                       for name in sorted(files))
    if (directory / "SHA256SUMS.txt").read_bytes() != expected.encode():
        raise ValueError("Release checksums differ")
    for file, names in bundles.items():
        manifest = skills.check_archive(directory / file)
        if (manifest["revision"] != revision or manifest["collection_version"] != data["version"]
                or manifest["collection"] != data["collection"] or sorted(manifest["skills"]) != names):
            raise ValueError(f"Wrong release identity or scope in {file}")
        for name in names:
            record = manifest["skills"][name]
            item = data["skills"][name]
            if (record["version"] != item["version"] or record["tree_sha256"] != item["tree_sha256"]
                    or skills.digest(skills.json_bytes(record["files"])) != item["tree_sha256"]):
                raise ValueError(f"Version or file hash mismatch in {file}: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Use a new directory outside tracked files")
    parser.add_argument("--verify", action="store_true", help="Only check an existing download")
    args = parser.parse_args()
    root = skills.ROOT
    data = versions.check(root)
    revision = skills.revision(root)
    if revision in {"working-tree", "source-snapshot"}:
        raise ValueError("Release checks require a clean Git checkout")
    target = args.directory.resolve()
    if not args.verify:
        label = f"research-collab-v{data['version']}"
        if target.exists():
            raise ValueError("Choose a new output directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            folder = Path(tmp) / "assets"
            names = sorted(data["skills"])
            skills.package(names, folder / f"{label}-all-skills.zip")
            for name in names:
                skills.package([name], folder / f"{name}-{label}.zip")
            shutil.copyfile(root / "versions.json", folder / "versions.json")
            sums = "".join(f"{skills.digest(p.read_bytes())}  {p.name}\n" for p in sorted(folder.iterdir()))
            (folder / "SHA256SUMS.txt").write_bytes(sums.encode())
            verify(folder, data, revision)
            folder.rename(target)
    verify(target, data, revision)
    print(f"Verified {data['collection']} v{data['version']} at {revision} ({len(data['skills'])} Skills)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Release validation failed: {error}")
