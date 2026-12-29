"""Create an embedded-CAB, per-user x64 MSI. Build only with CPython 3.12."""

import msilib
import sys
import uuid
from msilib import add_data, schema, sequence
from pathlib import Path

NAMESPACE = uuid.UUID("a941b446-e7cc-4fbe-9898-b0629fde9d21")


def guid(name: str) -> str:
    return "{" + str(uuid.uuid5(NAMESPACE, name)).upper() + "}"


def create(source: Path, destination: Path, version: str) -> None:
    """Use stable component IDs, HKCU key paths and explicit uninstall ownership."""
    if not msilib.AMD64 or not (source / "MonkeyClean.exe").is_file():
        raise ValueError("Expected an x64 portable build")
    if destination.exists():
        raise FileExistsError(destination)
    label = f"Monkey Clean {version}"
    # Separate names, key paths and component ownership allow side-by-side installs.
    short = "MC" + uuid.uuid5(NAMESPACE, version).hex[:6].upper()
    db = msilib.init_database(
        str(destination), schema, label, guid("Product:" + version), version, "MONKEY1117"
    )
    # 2 = compressed CAB. 8 = no elevated permissions required.
    summary = db.GetSummaryInformation(2)
    summary.SetProperty(msilib.PID_WORDCOUNT, 10)
    summary.SetProperty(msilib.PID_PAGECOUNT, 500)
    summary.Persist()
    msilib.add_tables(db, sequence)
    add_data(
        db,
        "Property",
        [
            ("UpgradeCode", guid("Upgrade:" + version)),
            ("ARPPRODUCTICON", "MonkeyClean.ico"),
            ("INSTALLLEVEL", "1"),
        ],
    )
    ico = Path(__file__).resolve().parents[1] / "src/monkeyclean/assets/monkey.ico"
    add_data(db, "Icon", [("MonkeyClean.ico", msilib.Binary(str(ico)))])
    add_data(
        db,
        "Directory",
        [
            ("TARGETDIR", None, "SourceDir"),
            ("LocalAppDataFolder", "TARGETDIR", "."),
            ("ProgramMenuFolder", "TARGETDIR", "."),
            ("INSTALLDIR", "LocalAppDataFolder", f"{short}|MonkeyClean-{version}"),
        ],
    )
    msilib.Feature(db, "Application", "Monkey Clean", "Monkey Clean", 1, directory="INSTALLDIR")
    cab = msilib.CAB("payload.cab")
    ids = {source: "INSTALLDIR"}
    for i, sub in enumerate(sorted(p for p in source.rglob("*") if p.is_dir())):
        ids[sub] = f"DIR{i:05d}"
        add_data(db, "Directory", [(ids[sub], ids[sub.parent], f"D{i:06d}|{sub.name}")])
    for i, (folder, identifier) in enumerate(ids.items()):
        component = f"C{i:05d}"
        registry = f"R{i:05d}"
        # 256 = 64-bit component, 4 = Registry table key path.
        add_data(
            db,
            "Component",
            [
                (
                    component,
                    guid(f"{version}/{folder.relative_to(source).as_posix()}"),
                    identifier,
                    260,
                    None,
                    registry,
                )
            ],
        )
        add_data(
            db,
            "Registry",
            [
                (
                    registry,
                    1,
                    rf"Software\MONKEY1117\MonkeyClean\{version}\Components",
                    component,
                    version,
                    component,
                )
            ],
        )
        add_data(db, "FeatureComponents", [("Application", component)])
        add_data(db, "RemoveFile", [(f"RM{i:05d}", component, None, identifier, 2)])
        for path in sorted(p for p in folder.iterdir() if p.is_file()):
            index = cab.index + 1
            file_id = f"F{index:06d}"
            cab.append(str(path), path.name, file_id)
            add_data(
                db,
                "File",
                [
                    (
                        file_id,
                        component,
                        f"{file_id}.BIN|{path.name}",
                        path.stat().st_size,
                        None,
                        None,
                        512,
                        index,
                    )
                ],
            )
            if path == source / "MonkeyClean.exe":
                add_data(
                    db,
                    "Shortcut",
                    [
                        (
                            "MonkeyCleanStart",
                            "ProgramMenuFolder",
                            f"{short}|{label}",
                            component,
                            f"[#{file_id}]",
                            None,
                            label,
                            None,
                            "MonkeyClean.ico",
                            0,
                            1,
                            "INSTALLDIR",
                        )
                    ],
                )
    cab.commit(db)
    print(f"MSI embedded {cab.index} files in {len(ids)} directories")


if __name__ == "__main__":
    create(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
