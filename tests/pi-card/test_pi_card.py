"""Offline regression tests for the `pi-card` skill (pure synthetic fixtures)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

SKILL_SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "pi-card" / "scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))

import fetch_group_works as fgw  # noqa: E402
import lint_dossier as ld  # noqa: E402


VALID_DOSSIER = """---
group_id: demo_jane-doe
pi: "Jane Doe"
institution: "Demo Institute of Microelectronics"
archetype: modeling-codesign
focus_tags:
  - ferroelectrics
relevance_to_me: high
status: active
last_verified: 2026-12-01
not_scientific_evidence: true
---

# Jane Doe 课题组研究简报

## 速览

- **定位**：专注于铁电相场建模与器件仿真的理论组。
- **核心优势**：相场与半导体输运耦合能力强。
- **近两年重点**：超薄铁电电容的动态开关与界面屏蔽建模。
- **对我的启发**：可借鉴其边界条件设置，暂不涉足低温光学。

| 课题组类型 | 近年节奏 | 常见合作形态 | 与我契合度 |
|---|---|---|---|
| 建模与仿真组 | 8–10 篇/年 | 3–5 人团队为主 | 高 |

## 1. 研究定位与核心优势

### 1.1 擅长做什么

- **多物理场建模**：把相场与泊松方程耦合用于器件仿真（[Doe et al., Nat. Mater. 2025](https://doi.org/10.1000/demo.2025.001)）。

### 1.2 明确不做什么

- **不做流片工艺**：不具备洁净室器件制造条件。

## 2. 研究演进与近两年重点

### 2.1 关键发展阶段

| 阶段 | 研究重心 | 标志性代表作 |
|---|---|---|
| `2022–2025` | 从材料相图延伸至器件级模拟 | [Doe et al., Nat. Mater. 2025](https://doi.org/10.1000/demo.2025.001) |

### 2.2 2025–2026 重点方向

- **界面屏蔽建模**：量化电极屏蔽长度对极化稳定性的影响。

## 5. 资料来源与使用说明

> [!NOTE]
> - **使用边界**：本简报为调研资料，不构成正式科学证据。
> - **完整账本**：[works.csv](./works.csv)
"""

VALID_WORKS_CSV = (
    "year,venue,title,doi,pi_role,work_type,topic_tag,playbook_tag,relevance_to_me,verification_source\n"
    "2025,Nature Materials,Demo Ferroelectric Modeling,10.1000/demo.2025.001,"
    "corresponding-lead,theory,ferroelectrics,concept-origin,high,crossref+openalex:2026-12-01\n"
)

VALID_PEER_WORKS_CSV = (
    "year,venue,title,doi,pi_role,work_type,topic_tag,playbook_tag,relevance_to_me,verification_source\n"
    "2026,Nature Electronics,Demo Ferroelectric Array,10.1000/smith.2026.002,"
    "corresponding-lead,experiment,ferroelectrics,device-translation,high,crossref+openalex:2026-12-02\n"
)

VALID_MATRIX = """# 跨组对比矩阵

| 课题组 | 机构 | 类型 | 代表方向 | 契合度 |
|---|---|---|---|---|
| Jane Doe | Demo Inst | 建模组 | 相场仿真 | 高 |
| John Smith | Demo Lab | 器件组 | 铁电阵列 | 高 |
"""

VALID_OVERVIEW = """---
doc_type: research-groups-overview
groups_covered: 2
last_verified: 2026-12-02
not_scientific_evidence: true
---

# 全局认知综述测试

## 速览

- **覆盖范围**：综合两组核验代表作，验证跨组 DOI 聚合与版式约束。

| 技术层 | 代表课题组 | 核心方向 | 对我方角色 |
|---|---|---|---|
| L1 建模 | Jane Doe | 相场仿真 | 边界条件参考 |
| L2 器件 | John Smith | 铁电阵列 | 工艺基线对标 |

## 1. 技术栈与进展

### 1.1 上游建模

上游理论团队以相场热力学确立新机制判据，并把仿真边界从静态相图推进至硅基集成与器件读出验证（[Doe et al., Nat. Mater. 2025](https://doi.org/10.1000/demo.2025.001)）。

### 1.2 下游阵列

下游器件团队正跳出静态线性乘加阵列，集中探索电荷域检索与低能耗阵列验证，强调机理纯度与系统级基准对标（[Smith et al., Nat. Electron. 2026](https://doi.org/10.1000/smith.2026.002)）。

## 2. 切入窗口与节奏

### 2.1 优先方向

1. **单器件解耦验证**
    - 使用 4 空格缩进嵌套列表验证格式。
    - 同步纳入脉冲延迟读出与循环涨落扫描。

### 2.2 跟踪节奏

按双周关注核心竞速组的新发代表作并增量更新，按季复盘上游相场源头与系统芯片基线。

> [!TIP]
> 随新组加入按层同步修订。

## 3. 资料来源与维护说明

> [!NOTE]
> - 非封存工作资料，不构成正式科学证据。
"""


class FetchHelperTests(unittest.TestCase):
    def test_clean_text_strips_html_entities_and_fixes_formulas(self) -> None:
        raw = "Tailored MoS <sub>2</sub> &amp; Hf <sub>0.5</sub> Zr <sub>0.5</sub> O <sub>2</sub>\u2010based FeFET"
        cleaned = fgw.clean_text(raw)
        self.assertNotIn("<sub>", cleaned)
        self.assertNotIn("&amp;", cleaned)
        self.assertIn("MoS2", cleaned)
        self.assertIn("&", cleaned)
        self.assertNotIn("\u2010", cleaned)

    def test_author_matching_handles_initials_and_hyphens(self) -> None:
        self.assertTrue(fgw.author_matches("Long-Qing Chen", ["Long-Qing Chen"]))
        self.assertTrue(fgw.author_matches("L. Q. Chen", ["Long-Qing Chen"]))
        self.assertTrue(fgw.author_matches("L.-Q. Chen", ["Long-Qing Chen"]))
        self.assertFalse(fgw.author_matches("Wei Chen", ["Long-Qing Chen"]))

    def test_normalize_doi(self) -> None:
        self.assertEqual(
            fgw.normalize_doi("https://doi.org/10.1038/s41467-026-78336-9."),
            "10.1038/s41467-026-78336-9",
        )

    def test_is_preprint_or_dataset_filters_preprints_and_repositories(self) -> None:
        self.assertTrue(fgw.is_preprint_or_dataset("preprint", "10.1000/custom.1", "Some Server"))
        self.assertTrue(fgw.is_preprint_or_dataset("dataset", "10.1000/data.1", "Data Portal"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.48550/arXiv.2501.01234", "arXiv"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "https://doi.org/10.5281/ZENODO.1234567", ""))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.2139/ssrn.4455667", "Elsevier"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.21203/rs.3.rs-12345/v1", ""))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.26434/chemrxiv-2025-abc12", ""))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.1101/2025.01.01.123456", ""))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.1000/other.1", "SSRN Electronic Journal"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.1000/other.2", "Research Square"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.1000/other.3", "Authorea Preprints"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.1000/other.4", "Zenodo Repository"))
        self.assertTrue(fgw.is_preprint_or_dataset("article", "10.1000/other.5", "arXiv (Cornell University)"))

        self.assertFalse(fgw.is_preprint_or_dataset("article", "10.1038/s41563-025-00001-x", "Nature Materials"))
        self.assertFalse(fgw.is_preprint_or_dataset("review", "10.1103/RevModPhys.96.015001", "Reviews of Modern Physics"))

    def test_filter_focus_works_counts_and_ranks_recent_2024_2026(self) -> None:
        works = [
            {"year": 2021, "venue": "Nature", "cited_by": 400, "n_authors": 5, "pi_is_corr": True, "doi": "10.1000/2021", "title": "Sliding Ferroelectricity in 2D Bilayers"},
            {"year": 2024, "venue": "Nat. Mater.", "cited_by": 95, "n_authors": 6, "pi_is_corr": True, "doi": "10.1000/2024hi", "title": "Hafnia FeFET Endurance Scaling"},
            {"year": 2025, "venue": "Adv. Mater.", "cited_by": 12, "n_authors": 4, "pi_is_corr": False, "doi": "10.1000/2025lo", "title": "Ferroelectric Domain Wall Switching"},
            {"year": 2025, "venue": "Science", "cited_by": 60, "n_authors": 8, "pi_is_corr": True, "doi": "10.1000/2025hi", "title": "AlScN Ferroelectric Capacitors"},
            {"year": 2026, "venue": "Nat. Electron.", "cited_by": 2, "n_authors": 5, "pi_is_corr": True, "doi": "10.1000/2026lo", "title": "Ultra-Thin Hafnia Synaptic Transistor"},
            {"year": 2026, "venue": "Nature", "cited_by": 11, "n_authors": 7, "pi_is_corr": True, "doi": "10.1000/2026hi", "title": "Sliding Ferroelectric Tunnel Junction"},
            {"year": 2026, "venue": "PRL", "cited_by": 30, "n_authors": 3, "pi_is_corr": True, "doi": "10.1000/offtopic", "title": "Superconducting Qubit Readout Cavities"},
        ]
        res = fgw.filter_focus_works(works, ["ferroelectric", "hafnia"])
        self.assertEqual(res["focus_works_count"], 6)
        self.assertEqual(
            [r["doi"] for r in res["top_focus_cited"][:3]],
            ["10.1000/2021", "10.1000/2024hi", "10.1000/2025hi"],
        )
        # 2026 works first (by year+citations), then 2024-2025 sorted strictly by citations
        self.assertEqual(
            [r["doi"] for r in res["recent_focus_2024_2026"]],
            [
                "10.1000/2026hi",
                "10.1000/2026lo",
                "10.1000/2024hi",
                "10.1000/2025hi",
                "10.1000/2025lo",
            ],
        )
        empty = fgw.filter_focus_works(works, [])
        self.assertEqual(empty["focus_works_count"], 0)
        self.assertEqual(empty["top_focus_cited"], [])

    def test_count_multi_pi_coauthored_by_ids_and_surnames(self) -> None:
        target_ids = ["https://openalex.org/A1", "https://openalex.org/A2"]
        target_names = ["Lei Ye", "Lei Tong"]
        works = [
            # Both target IDs and distinct surnames -> coauthored
            {"pi_matched_ids": ["https://openalex.org/A1", "https://openalex.org/A2"], "pi_matched_names": ["Lei Ye", "Lei Tong"]},
            # Solo PI -> not coauthored
            {"pi_matched_ids": ["https://openalex.org/A1"], "pi_matched_names": ["Lei Ye"]},
            # No OpenAlex IDs, but >=2 distinct target surnames -> coauthored
            {"pi_matched_ids": [], "pi_matched_names": ["L. Ye", "L. Tong"]},
        ]
        self.assertEqual(fgw.count_multi_pi_coauthored(works, target_ids, target_names), 2)

        # Same-surname multi-PI group: distinguished by distinct target author IDs, ignoring non-target IDs
        same_surname_ids = ["https://openalex.org/A10", "https://openalex.org/A20"]
        same_surname_names = ["Wei Zhang", "Tao Zhang"]
        same_surname_works = [
            {"pi_matched_ids": ["https://openalex.org/A10", "https://openalex.org/A20"], "pi_matched_names": ["Wei Zhang", "Tao Zhang"]},
            {"pi_matched_ids": ["https://openalex.org/A10", "https://openalex.org/A99"], "pi_matched_names": ["Wei Zhang", "Wen Zhang"]},
        ]
        self.assertEqual(
            fgw.count_multi_pi_coauthored(same_surname_works, same_surname_ids, same_surname_names),
            1,
        )

    def test_fetch_json_retries_429_and_5xx_with_jittered_backoff(self) -> None:
        class _FakeResp:
            def __init__(self, body: bytes) -> None:
                self._body = body

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        err_429 = urllib.error.HTTPError("https://api.example.org", 429, "Too Many Requests", {}, None)
        err_503 = urllib.error.HTTPError("https://api.example.org", 503, "Service Unavailable", {}, None)
        sleeps: list[float] = []

        with (
            mock.patch.object(
                fgw.urllib.request,
                "urlopen",
                side_effect=[err_429, err_429, err_503, _FakeResp(b'{"ok": true}')],
            ) as mock_open,
            mock.patch.object(fgw.time, "sleep", side_effect=sleeps.append),
        ):
            data = fgw.fetch_json("https://api.example.org/test")

        self.assertEqual(data, {"ok": True})
        self.assertEqual(mock_open.call_count, 4)
        self.assertEqual(len(sleeps), 3)
        for attempt, delay in enumerate(sleeps):
            self.assertGreaterEqual(delay, 1.5 * (attempt + 1) + 0.2)
            self.assertLessEqual(delay, 1.5 * (attempt + 1) + 0.8)

        # Non-retryable 404 raises immediately without sleeping
        err_404 = urllib.error.HTTPError("https://api.example.org", 404, "Not Found", {}, None)
        sleeps_404: list[float] = []
        with (
            mock.patch.object(fgw.urllib.request, "urlopen", side_effect=err_404),
            mock.patch.object(fgw.time, "sleep", side_effect=sleeps_404.append),
        ):
            with self.assertRaises(urllib.error.HTTPError):
                fgw.fetch_json("https://api.example.org/missing")
        self.assertEqual(sleeps_404, [])

    def test_discover_excludes_preprints_reports_focus_and_multi_pi(self) -> None:
        seed_work = {
            "id": "https://openalex.org/W1",
            "authorships": [
                {"author": {"id": "https://openalex.org/A1", "display_name": "Lei Ye"}, "institutions": [{"display_name": "Demo University"}]},
                {"author": {"id": "https://openalex.org/A2", "display_name": "Lei Tong"}, "institutions": [{"display_name": "Demo University"}]},
            ],
        }
        works_page = {
            "results": [
                {
                    "id": "https://openalex.org/W1",
                    "doi": "https://doi.org/10.1038/s41563-026-00001-x",
                    "type": "article",
                    "publication_year": 2026,
                    "publication_date": "2026-02-01",
                    "cited_by_count": 8,
                    "title": "Ferroelectric 2D Channel Transistor",
                    "primary_location": {"source": {"display_name": "Nature Materials"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A1", "display_name": "Lei Ye"}, "author_position": "last", "is_corresponding": True, "institutions": [{"display_name": "Demo University"}]},
                        {"author": {"id": "https://openalex.org/A2", "display_name": "Lei Tong"}, "author_position": "middle", "is_corresponding": True, "institutions": [{"display_name": "Demo University"}]},
                    ],
                },
                {
                    "id": "https://openalex.org/W2",
                    "doi": "https://doi.org/10.48550/arXiv.2601.00001",
                    "type": "preprint",
                    "publication_year": 2026,
                    "publication_date": "2026-01-10",
                    "cited_by_count": 0,
                    "title": "Ferroelectric Preprint Draft",
                    "primary_location": {"source": {"display_name": "arXiv"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A1", "display_name": "Lei Ye"}, "author_position": "last", "is_corresponding": True, "institutions": [{"display_name": "Demo University"}]},
                    ],
                },
                {
                    "id": "https://openalex.org/W3",
                    "doi": "https://doi.org/10.5281/zenodo.998877",
                    "type": "dataset",
                    "publication_year": 2025,
                    "publication_date": "2025-05-01",
                    "cited_by_count": 0,
                    "title": "Dataset for Ferroelectric Channel",
                    "primary_location": {"source": {"display_name": "Zenodo"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A1", "display_name": "Lei Ye"}, "author_position": "last", "is_corresponding": True, "institutions": [{"display_name": "Demo University"}]},
                    ],
                },
            ]
        }

        def _fake_fetch(url: str, *, mailto: str = fgw.DEFAULT_MAILTO, retries: int = 4) -> dict[str, object]:
            if "/works/https://doi.org/" in url:
                return seed_work
            return works_page

        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "corpus.json"
            buf = io.StringIO()
            with mock.patch.object(fgw, "fetch_json", side_effect=_fake_fetch), mock.patch.object(sys, "stdout", buf):
                rc = fgw.main([
                    "discover",
                    "--seed-dois", "10.1038/s41563-026-00001-x",
                    "--author-names", "Lei Ye,Lei Tong",
                    "--inst-keywords", "demo university",
                    "--focus-keywords", "ferroelectric",
                    "--out", str(out_path),
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            summary = payload["summary"]
            self.assertEqual(summary["clean_doi_works"], 1)
            self.assertEqual(summary["excluded_preprints_and_datasets_count"], 2)
            self.assertEqual(summary["multi_pi_coauthored_count"], 1)
            self.assertEqual(summary["focus_works_count"], 1)
            self.assertEqual(len(summary["top_focus_cited"]), 1)
            self.assertEqual(len(summary["recent_focus_2024_2026"]), 1)
            stdout_text = buf.getvalue()
            self.assertIn("Multi-PI coauthored: 1 / 1", stdout_text)
            self.assertIn("Focus works (ferroelectric): 1 / 1", stdout_text)

            # With --include-preprints, arXiv preprint is retained in clean_works
            out_inc = Path(tmp) / "corpus_inc.json"
            with mock.patch.object(fgw, "fetch_json", side_effect=_fake_fetch), mock.patch.object(sys, "stdout", io.StringIO()):
                rc_inc = fgw.main([
                    "discover",
                    "--seed-dois", "10.1038/s41563-026-00001-x",
                    "--author-names", "Lei Ye,Lei Tong",
                    "--inst-keywords", "demo university",
                    "--include-preprints",
                    "--out", str(out_inc),
                ])
            self.assertEqual(rc_inc, 0)
            payload_inc = json.loads(out_inc.read_text(encoding="utf-8"))
            self.assertEqual(payload_inc["summary"]["clean_doi_works"], 2)
            self.assertEqual(payload_inc["summary"]["excluded_preprints_and_datasets_count"], 1)

    def test_clean_text_preserves_prose_numbers_and_joins_chemical_formulas(self) -> None:
        prose_cases = [
            "Operation of 4.8-V FeFET with of 40-nm gate length",
            "An 8-bit 20.7 TOPS/W ReRAM Macro",
            "A 619-Pixel In-Sensor Array on 3-D Stacked Chip",
            "Scaling to 3-nm Node with of 180° Domain Rotation",
            "With 1.8-nm and With 5.5-nm HZO Film in Industrial 300-mm BEOL 3-D Integration",
            "In 0.5 V Bias On L1 Cache Exceeding 1010 Cycles",
        ]
        for text in prose_cases:
            self.assertEqual(fgw.clean_text(text), text)

        self.assertEqual(fgw.clean_text("Monolayer MoS <sub>2</sub> and MoS 2 Channels"), "Monolayer MoS2 and MoS2 Channels")
        self.assertEqual(fgw.clean_text("Ferroelectric HfO 2-based and ZrO 2 Capacitors"), "Ferroelectric HfO2-based and ZrO2 Capacitors")
        self.assertEqual(fgw.clean_text("Epitaxial BaTiO 3, PbTiO 3, BiFeO 3, SrTiO 3 Films"), "Epitaxial BaTiO3, PbTiO3, BiFeO3, SrTiO3 Films")
        self.assertEqual(fgw.clean_text("Doped Hf0.5 Zr0.5 O2 and Hf 0.5 Zr 0.5 O 2 Superlattice"), "Doped Hf0.5Zr0.5O2 and Hf0.5Zr0.5O2 Superlattice")
        self.assertEqual(fgw.clean_text("2D In 2 Se 3 and SiO 2 / TiO 2 Stacks"), "2D In2Se3 and SiO2 / TiO2 Stacks")

    def test_author_matches_rejects_full_given_initial_collisions(self) -> None:
        self.assertFalse(fgw.author_matches("Chao Li", ["Can Li"]))
        self.assertFalse(fgw.author_matches("Chen Li", ["Can Li"]))
        self.assertFalse(fgw.author_matches("Chao-Ming Li", ["Can Li"]))
        self.assertFalse(fgw.author_matches("Can Li", ["An Li"]))
        self.assertFalse(fgw.author_matches("Long-Wei Chen", ["Long-Qing Chen"]))
        self.assertFalse(fgw.author_matches("L. W. Chen", ["Long-Qing Chen"]))

        self.assertTrue(fgw.author_matches("C. Li", ["Can Li"]))
        self.assertTrue(fgw.author_matches("Can Li", ["C. Li"]))
        self.assertTrue(fgw.author_matches("Longqing Chen", ["Long-Qing Chen"]))
        self.assertTrue(fgw.author_matches("Wei D. Lu", ["Wei Lu"]))
        self.assertTrue(fgw.author_matches("X. R. Wang", ["Xinran Wang"]))

    def test_empty_domain_keywords_is_false_and_word_boundary_exclude_keywords(self) -> None:
        self.assertFalse(fgw.matches_domain_keywords("Ferroelectric Memory", []))
        self.assertTrue(fgw.matches_domain_keywords("Ferroelectric Memory", ["ferroelectric"]))
        self.assertFalse(fgw.matches_domain_keywords("Polymer Hydrogel", ["ferroelectric"]))

        self.assertFalse(fgw.matches_exclude_keywords("Heterogeneous Integration for Next-Generation Microprocessor", ["gene", "crop"]))
        self.assertTrue(fgw.matches_exclude_keywords("Gene Expression Mapping in Crop Yield", ["gene"]))
        self.assertTrue(fgw.matches_exclude_keywords("High-Throughput Crop Phenotyping", ["crop"]))

    def test_repo_mirrors_conference_paper_and_single_pi_variants(self) -> None:
        self.assertIn("conference-paper", fgw.VALID_TYPES)

        self.assertTrue(fgw.is_institutional_repo_mirror("10.17863/cam.123456"))
        self.assertTrue(fgw.is_institutional_repo_mirror("10.34734/fzj-2025-00123"))
        self.assertTrue(fgw.is_institutional_repo_mirror("10.18154/rwth-2025-09999"))
        self.assertTrue(fgw.is_institutional_repo_mirror("10.14279/depositonce-12345"))
        self.assertFalse(fgw.is_institutional_repo_mirror("10.1109/IEDM45741.2024.10000001"))

        # Single-PI spelling variants and ORCID-merged split IDs must NOT trigger multi-PI
        single_ids = {
            "https://openalex.org/A1": {"orcid": "0000-0001-2345-6789", "names": ["Xinran Wang"]},
            "https://openalex.org/A2": {"orcid": "0000-0001-2345-6789", "names": ["X. R. Wang"]},
        }
        self.assertFalse(fgw.is_multi_pi_discovery(["Xinran Wang", "X. Wang", "X. R. Wang"], single_ids))
        self.assertTrue(fgw.is_multi_pi_discovery(["Xinran Wang"], single_ids, explicit_multi_pi=True))
        self.assertTrue(fgw.is_multi_pi_discovery(["Lei Ye", "L. Ye", "Lei Tong", "L. Tong"]))
        self.assertTrue(fgw.is_multi_pi_discovery(["Wei Zhang", "Tao Zhang"]))

    def test_infer_pi_role_for_review_perspective(self) -> None:
        self.assertEqual(
            fgw.infer_pi_role("review-perspective", 3, True, ["last"], n_insts=1),
            "corresponding-lead",
        )
        self.assertEqual(
            fgw.infer_pi_role("review-perspective", 6, True, ["last"], n_insts=1),
            "corresponding-lead",
        )
        self.assertEqual(
            fgw.infer_pi_role("review-perspective", 73, True, ["last"], n_insts=25),
            "co-corresponding-review",
        )
        self.assertEqual(
            fgw.infer_pi_role("review-perspective", 20, False, ["middle"], n_insts=5),
            "coauthor",
        )

    def test_discover_v3_orcid_merge_mailto_conference_mirror_and_domain_guard(self) -> None:
        fetched_urls: list[str] = []
        seed_work = {
            "id": "https://openalex.org/W_seed",
            "authorships": [
                {
                    "author": {
                        "id": "https://openalex.org/A1",
                        "display_name": "Xinran Wang",
                        "orcid": "https://orcid.org/0000-0002-0000-1111",
                    },
                    "institutions": [{"display_name": "Nanjing University"}],
                }
            ],
        }
        orcid_authors = {
            "results": [
                {
                    "id": "https://openalex.org/A1",
                    "display_name": "Xinran Wang",
                    "last_known_institutions": [{"display_name": "Nanjing University"}],
                },
                {
                    "id": "https://openalex.org/A2",
                    "display_name": "X. R. Wang",
                    "affiliations": [{"institution": {"display_name": "Nanjing University"}}],
                },
            ]
        }
        works_a1 = {
            "results": [
                {
                    "id": "https://openalex.org/W_conf",
                    "doi": "https://doi.org/10.1109/IEDM.2025.0001",
                    "type": "conference-paper",
                    "publication_year": 2025,
                    "publication_date": "2025-12-01",
                    "cited_by_count": 15,
                    "title": "Heterogeneous Integration of 40-nm 2D Transistor",
                    "primary_location": {"source": {"display_name": "IEEE IEDM"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A1", "display_name": "Xinran Wang"}, "author_position": "last", "is_corresponding": True, "institutions": [{"display_name": "Nanjing University"}]},
                    ],
                },
                {
                    "id": "https://openalex.org/W_mirror",
                    "doi": "https://doi.org/10.17863/cam.999999",
                    "type": "article",
                    "publication_year": 2025,
                    "publication_date": "2025-06-01",
                    "cited_by_count": 1,
                    "title": "Mirror Record in Apollo Repository",
                    "primary_location": {"source": {"display_name": "Apollo"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A1", "display_name": "Xinran Wang"}, "author_position": "last", "is_corresponding": True, "institutions": [{"display_name": "Nanjing University"}]},
                    ],
                },
                {
                    "id": "https://openalex.org/W_homonym_no_inst",
                    "doi": "https://doi.org/10.3390/homonym.001",
                    "type": "article",
                    "publication_year": 2025,
                    "publication_date": "2025-07-01",
                    "cited_by_count": 2,
                    "title": "Unrelated Homonym Paper Missing Affiliation",
                    "primary_location": {"source": {"display_name": "MDPI Journal"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A1", "display_name": "Xinran Wang"}, "author_position": "first", "is_corresponding": False, "institutions": []},
                    ],
                },
            ]
        }
        works_a2 = {
            "results": [
                {
                    "id": "https://openalex.org/W_split",
                    "doi": "https://doi.org/10.1038/s41928-026-00002-x",
                    "type": "article",
                    "publication_year": 2026,
                    "publication_date": "2026-02-01",
                    "cited_by_count": 9,
                    "title": "Next-Generation 2D Microprocessor",
                    "primary_location": {"source": {"display_name": "Nature Electronics"}},
                    "authorships": [
                        {"author": {"id": "https://openalex.org/A2", "display_name": "X. R. Wang"}, "author_position": "last", "is_corresponding": True, "institutions": [{"display_name": "Nanjing University"}]},
                    ],
                }
            ]
        }

        def _fake_fetch(url: str, *, mailto: str = fgw.DEFAULT_MAILTO, retries: int = 4) -> dict[str, object]:
            fetched_urls.append(url)
            if "/works/https://doi.org/" in url:
                return seed_work
            if "/authors?filter=orcid:" in url:
                return orcid_authors
            if "author.id:A1" in url:
                return works_a1
            return works_a2

        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "v3_corpus.json"
            with (
                mock.patch.object(fgw, "fetch_json", side_effect=_fake_fetch),
                mock.patch.object(fgw.time, "sleep"),
                mock.patch.object(sys, "stdout", io.StringIO()),
            ):
                rc = fgw.main([
                    "discover",
                    "--seed-dois", "10.1038/s41928-026-00002-x",
                    "--author-names", "Xinran Wang,X. Wang,X. R. Wang",
                    "--inst-keywords", "nanjing university",
                    "--exclude-keywords", "gene,crop",
                    "--out", str(out_path),
                ])
            self.assertEqual(rc, 0)
            # Every OpenAlex URL includes mailto=
            self.assertTrue(fetched_urls)
            for u in fetched_urls:
                self.assertIn("mailto=", u)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            summary = payload["summary"]
            # Split A2 auto-merged via ORCID -> both conference-paper (A1) & article (A2) kept
            self.assertIn("https://openalex.org/A2", payload["resolved_author_ids"])
            self.assertEqual(summary["clean_doi_works"], 2)
            # Repo mirror counted separately; missing-inst homonym excluded (empty domain_keywords -> False)
            self.assertEqual(summary["excluded_repo_mirrors_count"], 1)
            self.assertEqual(summary["excluded_homonym_or_off_topic"], 1)
            # Single-PI spelling variants must NOT trigger multi_pi_coauthored_count
            self.assertNotIn("multi_pi_coauthored_count", summary)

    def test_verify_auto_detects_zh_and_en_output_layouts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Explicit path under 02_课题组/ auto-selects zh layout
            zh_dir = root / "02_课题组" / "华科_测试组"
            csv_p, raw_p, mode = fgw.resolve_output_layout(zh_dir, "auto")
            self.assertEqual((csv_p.name, raw_p.name, mode), ("论文台账.csv", "raw", "zh"))

            # 2. Directory outside 02_课题组/ with existing raw/ auto-selects zh layout
            zh_existing = root / "custom_dir"
            (zh_existing / "raw").mkdir(parents=True)
            csv_p2, raw_p2, mode2 = fgw.resolve_output_layout(zh_existing, "auto")
            self.assertEqual((csv_p2.name, raw_p2.name, mode2), ("论文台账.csv", "raw", "zh"))

            # 3. Clean English directory defaults to en layout, overridable by --layout zh
            en_dir = root / "research-groups" / "demo_pi"
            csv_p3, src_p3, mode3 = fgw.resolve_output_layout(en_dir, "auto")
            self.assertEqual((csv_p3.name, src_p3.name, mode3), ("works.csv", "sources", "en"))
            csv_p4, raw_p4, mode4 = fgw.resolve_output_layout(en_dir, "zh")
            self.assertEqual((csv_p4.name, raw_p4.name, mode4), ("论文台账.csv", "raw", "zh"))

            # 4. End-to-end mocked verify writes 论文台账.csv + raw/openalex_crossref_receipt.json
            cand_path = root / "cands.json"
            cand_path.write_text(
                json.dumps([
                    {
                        "doi": "10.1000/demo.2026.001",
                        "work_type": "experiment",
                        "topic_tag": "ferroelectric",
                        "playbook_tag": "device-demo",
                        "relevance_to_me": "high",
                    }
                ]),
                encoding="utf-8",
            )
            fake_cr = {
                "message": {
                    "items": [
                        {
                            "DOI": "10.1000/demo.2026.001",
                            "title": ["2D MoS <sub>2</sub> FeFET"],
                            "container-title": ["Nature Electronics"],
                            "published-online": {"date-parts": [[2026, 3, 1]]},
                            "author": [{"given": "Jane", "family": "Doe"}],
                        }
                    ]
                }
            }
            fake_oa = {
                "publication_year": 2026,
                "title": "2D MoS2 FeFET",
                "cited_by_count": 5,
                "primary_location": {"source": {"display_name": "Nature Electronics"}},
                "authorships": [
                    {
                        "author": {"display_name": "Jane Doe"},
                        "is_corresponding": True,
                        "author_position": "last",
                        "institutions": [{"display_name": "Demo Univ"}],
                    }
                ],
            }

            def _fake_fetch(url: str, *, mailto: str = fgw.DEFAULT_MAILTO, retries: int = 4) -> dict[str, object]:
                return fake_cr if "crossref.org" in url else fake_oa

            with (
                mock.patch.object(fgw, "fetch_json", side_effect=_fake_fetch),
                mock.patch.object(fgw.time, "sleep"),
                mock.patch.object(sys, "stdout", io.StringIO()),
            ):
                rc = fgw.main([
                    "verify",
                    "--candidates", str(cand_path),
                    "--author-names", "Jane Doe",
                    "--inst-keywords", "demo univ",
                    "--pi-label", "Jane Doe",
                    "--institution", "Demo Univ",
                    "--out-dir", str(zh_dir),
                ])
            self.assertEqual(rc, 0)
            self.assertTrue((zh_dir / "论文台账.csv").is_file())
            self.assertFalse((zh_dir / "works.csv").exists())
            receipt = json.loads((zh_dir / "raw" / "openalex_crossref_receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["layout"], "zh")
            self.assertEqual(receipt["curated_works_verified_count"], 1)


class LintDossierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "research-groups"
        self.group = self.root / "demo_jane-doe"
        self.group.mkdir(parents=True)
        (self.group / "works.csv").write_text(VALID_WORKS_CSV, encoding="utf-8")
        (self.group / "dossier.md").write_text(VALID_DOSSIER, encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_dossier_passes_zero_issues(self) -> None:
        checked, issues = ld.check_groups_root(self.root)
        self.assertEqual(checked, 1)
        self.assertEqual(issues, [])

    def test_detects_jargon_bare_doi_orphan_doi_and_bad_alert(self) -> None:
        bad = VALID_DOSSIER.replace(
            "专注于铁电相场建模与器件仿真的理论组。",
            "打造高 ROI 护城河闭环，参考 `10.1000/demo.2025.001` 与 [Unknown 2026](https://doi.org/10.1000/missing.999)。",
        ).replace("> [!NOTE]", "> [!info]- 展开")
        (self.group / "dossier.md").write_text(bad, encoding="utf-8")
        _checked, issues = ld.check_groups_root(self.root)
        joined = "\n".join(issues)
        self.assertIn("banned non-domain jargon `ROI`", joined)
        self.assertIn("banned non-domain jargon `护城河`", joined)
        self.assertIn("bare DOI string visible", joined)
        self.assertIn("not found in works.csv", joined)
        self.assertIn("unsupported alert `[!info]`", joined)

    def test_detects_3_space_nested_list_and_zotero_path_leak(self) -> None:
        bad = VALID_DOSSIER.replace(
            "- **不做流片工艺**：不具备洁净室器件制造条件。",
            "1. 工艺限制\n   - 见 C:\\Users\\demo\\Zotero\\storage\\ABC123",
        )
        (self.group / "dossier.md").write_text(bad, encoding="utf-8")
        _checked, issues = ld.check_groups_root(self.root)
        joined = "\n".join(issues)
        self.assertIn("indented by 3 spaces", joined)
        self.assertIn("forbidden local storage/user path", joined)

    def test_single_file_and_single_dir_cli_isolates_from_peer_wip(self) -> None:
        peer = self.root / "peer_wip"
        peer.mkdir(parents=True)
        (peer / "works.csv").write_text(VALID_WORKS_CSV, encoding="utf-8")
        (peer / "dossier.md").write_text(
            VALID_DOSSIER.replace("理论组。", "高 ROI 闭环 co-corresponding-review。"),
            encoding="utf-8",
        )

        # Full groups-root catches peer WIP errors (including co-corresponding-review enum leak)
        _c_all, issues_all = ld.check_groups_root(self.root)
        joined_all = "\n".join(issues_all)
        self.assertIn("banned non-domain jargon `ROI`", joined_all)
        self.assertIn("leaked raw works.csv enum", joined_all)

        # Single dossier file CLI checks ONLY demo_jane-doe and exits 0
        with mock.patch.object(sys, "stdout", io.StringIO()):
            rc_file = ld.main([str(self.group / "dossier.md")])
            rc_dir = ld.main([str(self.group)])
        self.assertEqual(rc_file, 0)
        self.assertEqual(rc_dir, 0)

        # Single dossier file still checks DOIs against sibling works.csv
        bad_orphan = VALID_DOSSIER.replace("10.1000/demo.2025.001", "10.1000/orphan.999")
        (self.group / "dossier.md").write_text(bad_orphan, encoding="utf-8")
        checked_bad, issues_bad = ld.check_target(self.group / "dossier.md")
        self.assertEqual(checked_bad, 1)
        self.assertTrue(any("not found in works.csv" in i for i in issues_bad))

    def test_overview_passes_in_groups_root_and_single_file_cli(self) -> None:
        peer = self.root / "demo_john-smith"
        peer.mkdir(parents=True)
        (peer / "works.csv").write_text(VALID_PEER_WORKS_CSV, encoding="utf-8")

        template_dir = self.root / "_template"
        template_dir.mkdir(parents=True)
        (template_dir / "works.csv").write_text(
            "year,venue,title,doi\n2026,Demo,Template Only,10.1000/template.000\n",
            encoding="utf-8",
        )

        (self.root / "matrix.md").write_text(VALID_MATRIX, encoding="utf-8")
        overview_path = self.root / "overview.md"
        overview_path.write_text(VALID_OVERVIEW, encoding="utf-8")

        # Full groups-root audits dossier + matrix + overview (5-col matrix ok, 4-col overview ok)
        checked_all, issues_all = ld.check_groups_root(self.root)
        self.assertEqual(checked_all, 3)
        self.assertEqual(issues_all, [])

        # Single-file check_target on overview.md aggregates cross-group DOIs
        checked_one, issues_one = ld.check_target(overview_path)
        self.assertEqual(checked_one, 1)
        self.assertEqual(issues_one, [])

        with mock.patch.object(sys, "stdout", io.StringIO()):
            self.assertEqual(ld.main([str(overview_path)]), 0)
            self.assertEqual(ld.main(["--groups-root", str(self.root)]), 0)

    def test_overview_enforces_cross_group_dois_structure_and_layout_limits(self) -> None:
        peer = self.root / "demo_john-smith"
        peer.mkdir(parents=True)
        (peer / "works.csv").write_text(VALID_PEER_WORKS_CSV, encoding="utf-8")

        template_dir = self.root / "_template"
        template_dir.mkdir(parents=True)
        (template_dir / "works.csv").write_text(
            "year,venue,title,doi\n2026,Demo,Template Only,10.1000/template.000\n",
            encoding="utf-8",
        )

        overview_path = self.root / "overview.md"

        # 1. Orphan DOI and _template-only DOI are rejected in both groups-root and single-target modes
        bad_doi = VALID_OVERVIEW.replace(
            "10.1000/smith.2026.002",
            "10.1000/template.000",
        )
        overview_path.write_text(bad_doi, encoding="utf-8")
        _c_root, issues_root = ld.check_groups_root(self.root)
        self.assertTrue(any("10.1000/template.000" in i for i in issues_root), issues_root)
        _c_one, issues_one = ld.check_target(overview_path)
        self.assertTrue(any("10.1000/template.000" in i for i in issues_one), issues_one)

        # 2. YAML flag, jargon, GFM alert, 2-space indent, and 5-column table limit
        bad_layout = (
            VALID_OVERVIEW
            .replace("not_scientific_evidence: true\n", "")
            .replace("验证跨组 DOI 聚合与版式约束", "用 ROI 和沉淀做护城河")
            .replace("> [!TIP]", "> [!info] 非法提示框")
            .replace("    - 使用 4 空格缩进", "  - 使用 2 空格缩进")
            .replace("| 技术层 | 代表课题组 | 核心方向 | 对我方角色 |", "| 技术层 | 代表课题组 | 核心方向 | 对我方角色 | 多余列 |")
            .replace("|---|---|---|---|", "|---|---|---|---|---|")
            .replace("| L1 建模 | Jane Doe | 相场仿真 | 边界条件参考 |", "| L1 建模 | Jane Doe | 相场仿真 | 边界条件参考 | 多余 |")
        )
        overview_path.write_text(bad_layout, encoding="utf-8")
        _c_bad, issues_bad = ld.check_target(overview_path)
        joined = "\n".join(issues_bad)
        self.assertIn("not_scientific_evidence: true", joined)
        self.assertIn("banned non-domain jargon `ROI`", joined)
        self.assertIn("banned non-domain jargon `沉淀`", joined)
        self.assertIn("banned non-domain jargon `护城河`", joined)
        self.assertIn("unsupported alert `[!info]`", joined)
        self.assertIn("indented by 2 spaces", joined)
        self.assertIn("table has 5 columns (max 4 for overview)", joined)

        # 3. Top callout above ## 速览, wrong first H2, and insufficient H3 count
        bad_callout = VALID_OVERVIEW.replace("## 速览", "> 顶部免责\n\n## 速览")
        overview_path.write_text(bad_callout, encoding="utf-8")
        _c_co, issues_co = ld.check_target(overview_path)
        self.assertTrue(any("remove top disclaimer callout" in i for i in issues_co), issues_co)

        bad_h2_h3 = (
            VALID_OVERVIEW
            .replace("## 速览", "## 引言")
            .replace("### 1.2 下游阵列", "#### 1.2 下游阵列")
        )
        overview_path.write_text(bad_h2_h3, encoding="utf-8")
        _c_h, issues_h = ld.check_target(overview_path)
        joined_h = "\n".join(issues_h)
        self.assertIn("first H2 must be `## 速览`", joined_h)
        self.assertIn("only 3 H3 subheadings", joined_h)

    def test_narrative_prose_fences_and_structural_hygiene_guards(self) -> None:
        peer = self.root / "demo_john-smith"
        peer.mkdir(parents=True)
        (peer / "works.csv").write_text(VALID_PEER_WORKS_CSV, encoding="utf-8")

        long_prose = "这是一段用于测试中文综述自然叙事段落的连贯正文，" * 8 + "收尾校验。"
        alert_body = "这是提示框内连贯判断句，验证剥离引用前缀后二百八十字内可正常通过。" * 4
        rich = VALID_OVERVIEW.replace(
            "## 1. 技术栈与进展",
            (
                "## 1. 技术栈与进展\n\n"
                "```mermaid\n"
                "flowchart TD\n"
                "    A[\"L1 物理(括号)与 | 竖线\"] --> B[\"L2 下游阵列\"]\n"
                "```\n\n"
                f"{long_prose}\n\n"
                "> [!IMPORTANT]\n"
                f"> {alert_body}（[Doe 2025](https://doi.org/10.1000/demo.2025.001)；[Smith 2026](https://doi.org/10.1000/smith.2026.002)）\n"
            ),
        )
        overview_path = self.root / "overview.md"
        overview_path.write_text(rich, encoding="utf-8")
        _c, issues = ld.check_target(overview_path)
        self.assertEqual(issues, [])

        bad = (
            VALID_OVERVIEW
            .replace("    - 同步纳入脉冲延迟读出与循环涨落扫描。\n", "")
            .replace(
                "上游理论团队以相场热力学确立新机制判据，并把仿真边界从静态相图推进至硅基集成与器件读出验证（[Doe et al., Nat. Mater. 2025](https://doi.org/10.1000/demo.2025.001)）。",
                "- " + "这是一条故意超长用于触发列表字数限制的测试条目。" * 7 + "（[Doe 2025](https://doi.org/10.1000/demo.2025.001)）",
            )
            .replace(
                "下游器件团队正跳出静态线性乘加阵列，集中探索电荷域检索与低能耗阵列验证，强调机理纯度与系统级基准对标（[Smith et al., Nat. Electron. 2026](https://doi.org/10.1000/smith.2026.002)）。",
                "- 参见 [Smith 2026](https://doi.org/10.1000/smith.2026.002)。",
            )
            .replace(
                "按双周关注核心竞速组的新发代表作并增量更新，按季复盘上游相场源头与系统芯片基线。",
                "- 按双周关注核心竞速组。",
            )
        )
        overview_path.write_text(bad, encoding="utf-8")
        _c2, issues2 = ld.check_target(overview_path)
        joined2 = "\n".join(issues2)
        self.assertIn("single-child nested bullet", joined2)
        self.assertIn("bullet too long", joined2)
        self.assertIn("narrative prose paragraph", joined2)

        main_l, foot_l = ld.split_footer(["## 1. 总览", "正文", "## 4. 维护与边界说明", "> [!NOTE]", "> 说明"], 1)
        self.assertEqual(len(main_l), 2)
        self.assertEqual(len(foot_l), 3)

    def test_chinese_02_layout_groups_root_and_single_targets(self) -> None:
        ws_root = Path(self.tmp.name) / "zh_landscape"
        zh_groups = ws_root / "02_课题组"
        g1 = zh_groups / "示范_张一"
        g2 = zh_groups / "示范_李二"
        g1.mkdir(parents=True)
        g2.mkdir(parents=True)
        (g1 / "论文台账.csv").write_text(VALID_WORKS_CSV, encoding="utf-8")
        (g1 / "简报.md").write_text(VALID_DOSSIER, encoding="utf-8")
        (g2 / "论文台账.csv").write_text(VALID_PEER_WORKS_CSV, encoding="utf-8")
        (zh_groups / "跨组热点矩阵.md").write_text(VALID_MATRIX, encoding="utf-8")
        (zh_groups / "全局认知综述.md").write_text(VALID_OVERVIEW, encoding="utf-8")

        # 1. groups-root and workspace-root detection both audit all 3 Chinese docs with 0 issues
        c_root, iss_root = ld.check_groups_root(zh_groups)
        self.assertEqual(c_root, 3)
        self.assertEqual(iss_root, [])

        c_ws, iss_ws = ld.check_target(ws_root)
        self.assertEqual(c_ws, 3)
        self.assertEqual(iss_ws, [])

        # 2. Single-file and single-group folder targets work on Chinese filenames
        for tgt in (g1 / "简报.md", g1, zh_groups / "跨组热点矩阵.md", zh_groups / "全局认知综述.md"):
            c_one, iss_one = ld.check_target(tgt)
            self.assertEqual(c_one, 1)
            self.assertEqual(iss_one, [], f"unexpected issues on {tgt}: {iss_one}")

        # 3. Orphan DOI in 全局认知综述.md is caught against 论文台账.csv
        bad_zh_ov = VALID_OVERVIEW.replace("10.1000/smith.2026.002", "10.1000/missing.999")
        (zh_groups / "全局认知综述.md").write_text(bad_zh_ov, encoding="utf-8")
        _c_bad, iss_bad = ld.check_target(zh_groups / "全局认知综述.md")
        self.assertTrue(any("10.1000/missing.999" in i for i in iss_bad), iss_bad)


if __name__ == "__main__":
    unittest.main()
