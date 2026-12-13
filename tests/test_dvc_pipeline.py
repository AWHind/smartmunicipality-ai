"""Pipeline DVC (dvc.yaml, params.yaml, src/pipeline/).

Données synthétiques dans des dossiers temporaires. train.py et les scripts ONNX sont remplacés
par des doublures : aucun entraînement ni export n'a lieu ici. Le comportement réel de DVC est
vérifié dans un projet jouet isolé, dont la commande « train » ne fait que créer un témoin.
"""

import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest
import torch
import yaml

import src.models
from src import pipeline
from src.models.architecture import build_model
from src.pipeline import evaluate_stage, export_stage, train_stage
from src.utils.config import load_yaml

ROOT = Path(__file__).resolve().parents[1]
API_MODEL = "models/onnx/R1_unet_resnet34_shapefix.onnx"


def _stages():
    return load_yaml(ROOT / "dvc.yaml")["stages"]


def _out_paths(stage):
    items = stage.get("outs", []) + stage.get("metrics", [])
    return [next(iter(o)) if isinstance(o, dict) else o for o in items]


# --------------------------------------------------------------- fichiers du dépôt


def test_train_stage_is_frozen_and_protected():
    train = _stages()["train"]
    assert train["frozen"] is True
    assert train["outs"] == [
        {"models/pipeline/best.pt": {"persist": True, "remote": "models"}}
    ]


def test_outputs_never_overlap_existing_artifacts():
    tracked = ["data"] + [
        p.relative_to(ROOT).with_suffix("").as_posix()
        for p in (ROOT / "models").rglob("*.dvc")
    ]
    assert API_MODEL in tracked and "models/checkpoints" in tracked
    for name, stage in _stages().items():
        for out in _out_paths(stage):
            for t in tracked:
                a, b = Path(out), Path(t)
                assert not a.is_relative_to(b) and not b.is_relative_to(a), (name, out)


def test_code_dependencies_exist_and_test_split_is_not_evaluated():
    for name, stage in _stages().items():
        for dep in stage["deps"]:
            if dep.startswith("src/"):
                assert (ROOT / dep).is_file(), dep
        if (
            name != "prepare"
        ):  # prepare convertit les masques des trois splits, sans modèle
            assert "data/testing" not in stage["deps"], name
        assert "src.models.test" not in stage["cmd"]
    assert evaluate_stage.SPLIT == "val"


def test_params_match_r1_config():
    params = load_yaml(ROOT / "params.yaml")
    r1 = load_yaml(ROOT / "configs/r1_unet_wce_dice.yaml")
    assert pipeline.config_differences(params, r1) == {}
    assert params["data"]["manifest"] == "artifacts/processed/manifest.csv"
    final = load_yaml(ROOT / "configs/final_test.yaml")
    assert params["checkpoint"]["sha256"] in {m["sha256"] for m in final["models"]}


def test_params_match_real_checkpoint(monkeypatch):
    params = load_yaml(ROOT / "params.yaml")
    source = ROOT / params["checkpoint"]["source"]
    if not source.is_file():
        pytest.skip("checkpoint R1 absent (dvc pull models/checkpoints.dvc)")
    monkeypatch.chdir(ROOT)
    pipeline.check_checkpoint_sha(source, params)  # lecture seule
    pipeline.check_consistency(
        params, torch.load(source, map_location="cpu", weights_only=False)
    )


# --------------------------------------------------------------- adaptateurs


@pytest.fixture(scope="module")
def synthetic_checkpoint(tmp_path_factory):
    """Un seul faux checkpoint (94 Mo, poids aléatoires) pour tout le module."""
    params = load_yaml(ROOT / "params.yaml")
    params["data"]["image_size"] = 64
    cfg = {k: params[k] for k in pipeline.TRAIN_KEYS}
    cfg = json.loads(json.dumps(cfg)) | {"cli_overrides": {}, "source_config": "x"}
    cfg["data"]["manifest"] = "data/processed/manifest.csv"  # comme le vrai checkpoint
    torch.manual_seed(0)
    model = build_model("unet", "resnet34", 3, pretrained=False)
    path = tmp_path_factory.mktemp("checkpoint") / "best.pt"
    torch.save(
        {
            "model_state": model.state_dict(),
            "cfg": cfg,
            "ds_cfg": load_yaml(ROOT / "configs/dataset.yaml"),
            "epoch": 1,
            "val_miou_fg": 0.1,
            "run_dir": "synthetique",
            "mlflow_run_id": "aucun",
        },
        path,
    )
    params["checkpoint"]["sha256"] = sha = pipeline.sha256(path)
    yield path, params
    assert pipeline.sha256(path) == sha  # aucun test n'a modifié le fichier partagé


@pytest.fixture
def stage_project(project, synthetic_checkpoint):
    """Mini-projet de conftest.py, réorganisé selon les chemins attendus par le pipeline.

    Les images « test » restent introuvables : toute lecture du test échouerait.
    """
    (project / "data/processed").rename(project / "data/tmp")
    (project / "artifacts").mkdir()
    (project / "data/tmp").rename(project / "artifacts/processed")
    (project / "raw/train").rename(project / "data/training")
    (project / "raw/val").rename(project / "data/validation")
    (project / "raw/test").rename(project / "raw/inaccessible")
    manifest = project / "artifacts/processed/manifest.csv"
    text = manifest.read_text(encoding="utf-8")
    for old, new in (
        ("data/processed", "artifacts/processed"),
        ("raw/train", "data/training"),
        ("raw/val", "data/validation"),
        ("raw/test", "data/testing"),
    ):
        text = text.replace(old, new)
    manifest.write_text(text, encoding="utf-8")

    shared, params = synthetic_checkpoint
    best = project / "models/pipeline/best.pt"
    best.parent.mkdir(parents=True)
    os.link(shared, best)  # lien physique : 94 Mo au total, et non par test
    _write_params(params)
    api = project / API_MODEL
    api.parent.mkdir(parents=True)
    api.write_bytes(b"modele de l'API")
    return project


def _write_params(params):
    Path("params.yaml").write_text(yaml.safe_dump(params), encoding="utf-8")


@pytest.fixture
def fake_train(monkeypatch):
    calls = []

    def main(argv):
        calls.append(load_yaml(argv[1]))
        Path("runs/faux").mkdir(parents=True)
        Path("runs/faux/best.pt").write_bytes(b"poids")
        return Path("runs/faux")

    fake = types.SimpleNamespace(main=main)
    monkeypatch.setitem(sys.modules, "src.models.train", fake)
    monkeypatch.setattr(src.models, "train", fake, raising=False)
    return calls


@pytest.mark.parametrize("value", [None, "", "0", "true"])
def test_training_refused_without_authorisation(
    stage_project, fake_train, monkeypatch, value
):
    monkeypatch.delenv("ALLOW_TRAINING", raising=False)
    if value is not None:
        monkeypatch.setenv("ALLOW_TRAINING", value)
    with pytest.raises(SystemExit, match="ALLOW_TRAINING"):
        train_stage.main(["--out", "models/pipeline/autre.pt"])
    assert fake_train == []


def test_training_refused_if_checkpoint_exists(stage_project, fake_train, monkeypatch):
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    before = pipeline.sha256("models/pipeline/best.pt")
    with pytest.raises(SystemExit, match="existe déjà"):
        train_stage.main([])
    assert fake_train == [] and pipeline.sha256("models/pipeline/best.pt") == before


def test_authorised_training_passes_only_expected_sections(
    stage_project, fake_train, monkeypatch
):
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    train_stage.main(["--out", "models/pipeline/nouveau.pt"])
    assert list(fake_train[0]) == list(pipeline.TRAIN_KEYS)  # pas de « checkpoint »
    assert Path("models/pipeline/nouveau.pt").read_bytes() == b"poids"


def test_evaluate_stage_writes_stable_validation_metrics(stage_project):
    evaluate_stage.main([])
    out = Path("reports/pipeline/metrics.json")
    first = out.read_bytes()
    report = json.loads(first)
    assert report["split"] == "val" and report["global"]["n_images"] == 8
    assert 0 <= report["global"]["miou_fg"] <= 1
    assert not {"latency", "evaluated_at", "git_commit"} & set(report)
    with pytest.raises(SystemExit, match="existe déjà"):
        evaluate_stage.main([])
    evaluate_stage.main(["--out", "reports/pipeline/bis.json"])
    assert Path("reports/pipeline/bis.json").read_bytes() == first
    assert not Path("mlflow").exists() and not Path("reports/eval").exists()


@pytest.fixture
def no_compute(monkeypatch):
    """Toute évaluation ou tout export déclenché malgré un refus fait échouer le test."""
    from src.models import evaluate, export_onnx, onnx_fix_output_shape

    def forbidden(argv):
        pytest.fail("calcul lancé malgré un contrôle en échec")

    for module in (evaluate, export_onnx, onnx_fix_output_shape):
        monkeypatch.setattr(module, "main", forbidden)


@pytest.mark.parametrize("stage", [evaluate_stage, export_stage])
def test_refused_before_any_computation(stage_project, no_compute, monkeypatch, stage):
    params = load_yaml("params.yaml")

    # 1. checkpoint remplacé : refus AVANT même de le charger
    with monkeypatch.context() as m:
        m.setattr(torch, "load", lambda *a, **k: pytest.fail("fichier inconnu chargé"))
        _write_params(params | {"checkpoint": {"sha256": "0" * 64}})
        with pytest.raises(SystemExit, match="SHA256"):
            stage.main([])
    # 2. checkpoint absent
    _write_params(params)
    with pytest.raises(SystemExit, match="absent"):
        stage.main(["--checkpoint", "models/pipeline/absent.pt"])
    # 3. params.yaml différent de la configuration d'entraînement
    _write_params(params | {"train": params["train"] | {"lr": 0.1}})
    with pytest.raises(SystemExit, match="train.lr"):
        stage.main([])
    # 4. configs/dataset.yaml différent
    _write_params(params)
    dataset = Path("configs/dataset.yaml")
    original = dataset.read_text(encoding="utf-8")
    dataset.write_text(original.replace("tolerance: 40", "tolerance: 41"), "utf-8")
    with pytest.raises(SystemExit, match="dataset_config"):
        stage.main([])
    dataset.write_text(original, encoding="utf-8")
    # 5. image du test glissée dans les lignes « val »
    manifest = Path("artifacts/processed/manifest.csv")
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(text.replace("data/validation", "data/testing", 1), "utf-8")
    with pytest.raises(SystemExit, match="hors de data/validation/"):
        stage.main([])


@pytest.mark.parametrize(
    "target",
    [
        API_MODEL,
        "models/onnx/nouveau.onnx",
        "models/checkpoints/x",
        "models/pipeline/../onnx/nouveau.onnx",
        "data/x",
        "reports/final_test/x",
    ],
)
def test_outputs_outside_pipeline_folders_refused(
    stage_project, no_compute, fake_train, monkeypatch, target
):
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    for stage in (train_stage, evaluate_stage, export_stage):
        with pytest.raises(SystemExit, match="Sortie interdite"):
            stage.main(["--out", target])
    with pytest.raises(SystemExit, match="Sortie interdite"):
        export_stage.main(["--report", target])
    assert fake_train == []


def _fake_onnx(monkeypatch, overall=True):
    """Doublures des deux scripts ONNX : vérifient les chemins reçus, n'exportent rien."""
    from src.models import export_onnx, onnx_fix_output_shape

    seen = []

    def options(argv):
        seen.append(dict(zip(argv[::2], argv[1::2])))
        return seen[-1]

    def export(argv):
        o = options(argv)
        folder = Path(o["--out-dir"])
        folder.mkdir(parents=True)
        (folder / f"{o['--onnx-name']}.onnx").write_bytes(b"brut")
        (folder / f"{o['--model-id']}_onnx_metadata.json").write_text("{}")

    def fix(argv):
        o = options(argv)
        assert o["--sha256"] == pipeline.sha256(o["--src"])
        assert Path(o["--src-meta"]).is_file()
        Path(o["--dst"]).write_bytes(b"corrige")
        rep = Path(o["--report-dir"])
        rep.mkdir()
        result = {
            "declared_output_after": ["batch", 3, 64, 64],
            "tolerances": {},
            "validation_aggregate": {"max_abs_logit_diff": 1e-5},
            "verdict": {"overall": overall},
            "test_split_accessed": False,
        }
        (rep / "parity_metrics.json").write_text(json.dumps(result))

    monkeypatch.setattr(export_onnx, "main", export)
    monkeypatch.setattr(onnx_fix_output_shape, "main", fix)
    return seen


def test_export_stage_uses_only_temporary_and_pipeline_paths(
    stage_project, monkeypatch
):
    seen = _fake_onnx(monkeypatch)
    export_stage.main([])
    assert Path("models/pipeline/model.onnx").read_bytes() == b"corrige"
    parity = json.loads(Path("reports/pipeline/parity.json").read_text("utf-8"))
    assert parity["onnx_sha256"] == pipeline.sha256("models/pipeline/model.onnx")
    # aucun chemin laissé à sa valeur par défaut (models/onnx) ni situé dans le projet
    for call, names in zip(
        seen,
        (
            ("--out-dir", "--report-dir"),
            ("--src", "--src-meta", "--dst", "--dst-meta", "--report-dir"),
        ),
    ):
        for name in names:
            assert not Path(call[name]).resolve().is_relative_to(stage_project), name
        assert call["--manifest"] == "artifacts/processed/manifest.csv"
    assert Path(API_MODEL).read_bytes() == b"modele de l'API"
    assert [p.name for p in Path("models/onnx").iterdir()] == [Path(API_MODEL).name]


def test_export_stage_publishes_nothing_if_parity_fails(stage_project, monkeypatch):
    _fake_onnx(monkeypatch, overall=False)
    with pytest.raises(SystemExit, match="Parité non conforme"):
        export_stage.main([])
    assert not Path("models/pipeline/model.onnx").exists()
    assert not Path("reports/pipeline/parity.json").exists()


def test_adapter_options_exist_in_real_scripts(capsys):
    """Les doublures ci-dessus ne masquent pas une option renommée dans les vrais scripts."""
    from src.models import export_onnx, onnx_fix_output_shape

    expected = {
        export_onnx: "--checkpoint --sha256 --model-id --onnx-name --out-dir --report-dir "
        "--manifest --bench-n --warmup",
        onnx_fix_output_shape: "--src --sha256 --src-meta --dst --dst-meta --report-dir "
        "--manifest",
    }
    for module, options in expected.items():
        with pytest.raises(SystemExit):
            module.main(["--help"])
        text = capsys.readouterr().out
        assert all(f"{o} " in text for o in options.split())


# --------------------------------------------------------------- DVC réel, projet jouet


@pytest.fixture
def toy(tmp_path, monkeypatch):
    """Projet DVC isolé : même structure train -> evaluate que dvc.yaml, commandes factices."""
    monkeypatch.chdir(tmp_path)
    env = os.environ | {
        "DVC_NO_ANALYTICS": "1",
        "DVC_SITE_CACHE_DIR": str(tmp_path / "site"),
        "DVC_GLOBAL_CONFIG_DIR": str(tmp_path / "global"),
        "DVC_SYSTEM_CONFIG_DIR": str(tmp_path / "system"),
    }
    env.pop("ALLOW_TRAINING", None)

    def dvc(*args):
        r = subprocess.run(
            [sys.executable, "-m", "dvc", *args],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        out = r.stdout + r.stderr
        print(f"$ dvc {' '.join(args)}  [code {r.returncode}]\n{out}")
        return r.returncode, out

    (tmp_path / "toy_train.py").write_text(
        "open('TEMOIN_TRAIN', 'w').close()\nopen('best.pt', 'w').write('NOUVEAU')\n"
    )
    (tmp_path / "toy_eval.py").write_text(
        "open('metrics.json', 'w').write('{\"score\": 1}')\n"
    )
    (tmp_path / "params.yaml").write_text("lr: 1\n")
    python = f'"{sys.executable}"'
    stages = {
        "train": {
            "frozen": True,
            "cmd": f"{python} toy_train.py",
            "deps": ["toy_train.py"],
            "params": ["lr"],
            "outs": [{"best.pt": {"persist": True, "remote": "models"}}],
        },
        "evaluate": {
            "cmd": f"{python} toy_eval.py",
            "deps": ["best.pt", "toy_eval.py"],
            "metrics": [{"metrics.json": {"cache": False}}],
        },
    }
    (tmp_path / "dvc.yaml").write_text(yaml.safe_dump({"stages": stages}))
    assert dvc("init", "--no-scm", "-q")[0] == 0
    assert dvc("remote", "add", "models", str(tmp_path / "distant"), "-q")[0] == 0
    return tmp_path, dvc


def test_frozen_train_never_runs_in_toy_project(toy):
    path, dvc = toy
    best, marker = path / "best.pt", path / "TEMOIN_TRAIN"

    # checkpoint absent : erreur, jamais d'entraînement
    for args in (["repro"], ["repro", "--force"], ["repro", "train", "--force"]):
        code, out = dvc(*args)
        assert code != 0 and "missing data" in out and not marker.exists(), args
    assert not best.exists()

    # checkpoint importé puis enregistré sans exécuter la commande
    best.write_text("R1")
    assert dvc("commit", "-f", "train")[0] == 0
    assert best.read_text() == "R1" and (path / "dvc.lock").is_file()

    # repro, avec ou sans --force, y compris après modification du code ou des paramètres
    for change in (None, "code", "params"):
        if change == "code":
            script = path / "toy_train.py"
            script.write_text(script.read_text() + "# modif\n")
        if change == "params":
            (path / "params.yaml").write_text("lr: 2\n")
        for args in (["repro"], ["repro", "--force"], ["repro", "-s", "-f", "train"]):
            assert dvc(*args)[0] == 0
            assert not marker.exists() and best.read_text() == "R1", (change, args)
    assert (path / "metrics.json").exists()  # le stage non gelé, lui, a bien tourné
    assert "train:" not in dvc("status")[1]

    # limite de DVC : un checkpoint remplacé est accepté -> d'où checkpoint.sha256
    best.write_text("AUTRE")
    assert dvc("repro", "train")[0] == 0 and not marker.exists()

    # contrôle positif : dégelé, le même stage exécute bien sa commande
    (path / "params.yaml").write_text("lr: 3\n")
    assert dvc("unfreeze", "train")[0] == 0
    assert dvc("repro", "train")[0] == 0 and marker.exists()


def test_missing_checkpoint_is_restored_by_pull_in_toy_project(toy):
    path, dvc = toy
    best = path / "best.pt"
    best.write_text("R1")
    assert dvc("commit", "-f", "train")[0] == 0
    assert dvc("push", "train")[0] == 0 and (path / "distant").is_dir()
    best.rename(path / "mis_de_cote.pt")
    (path / ".dvc/cache").rename(path / "cache_mis_de_cote")
    assert dvc("pull", "train")[0] == 0
    assert best.read_text() == "R1" and not (path / "TEMOIN_TRAIN").exists()
