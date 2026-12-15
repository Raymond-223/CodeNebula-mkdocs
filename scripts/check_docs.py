#!/usr/bin/env python3
from pathlib import Path
import ast
import re
import runpy
import sys
import xml.etree.ElementTree as ET
import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
errors = []

EXPECTED_SECTIONS = [
    'mathematics', 'reinforcement-learning', 'game-theory', 'multi-agent-systems',
    'control-theory', 'robotics', 'perception', 'distributed-systems',
    'software-engineering', 'simulation-sim2real', 'robustness-safety',
    'human-ai-interaction',
]
SECTION_PATHS = {
    'mathematics': 'foundations/mathematics',
    'control-theory': 'foundations/control-theory',
    'reinforcement-learning': 'decision-learning/reinforcement-learning',
    'game-theory': 'decision-learning/game-theory',
    'multi-agent-systems': 'decision-learning/multi-agent-systems',
    'robotics': 'robotics-perception/robotics',
    'perception': 'robotics-perception/perception',
    'distributed-systems': 'systems-simulation/distributed-systems',
    'software-engineering': 'systems-simulation/software-engineering',
    'simulation-sim2real': 'systems-simulation/simulation-sim2real',
    'robustness-safety': 'safety-human-factors/robustness-safety',
    'human-ai-interaction': 'safety-human-factors/human-ai-interaction',
}
EXPECTED_DOMAINS = [
    'Foundations', 'Decision & Learning', 'Robotics & Perception',
    'Systems & Simulation', 'Safety & Human Factors',
]
ENGINEERING_SECTIONS = {
    'robotics', 'perception', 'distributed-systems', 'software-engineering',
    'simulation-sim2real',
}
THEORY_SECTIONS = {
    'mathematics', 'game-theory', 'reinforcement-learning',
    'multi-agent-systems', 'control-theory',
}


def strip_fences(text: str) -> str:
    out, inside, marker = [], False, None
    for line in text.splitlines():
        m = re.match(r'\s*(```+|~~~+)', line)
        if m:
            c = m.group(1)[0]
            if not inside:
                inside, marker = True, c
            elif c == marker:
                inside, marker = False, None
            out.append('')
            continue
        out.append('' if inside else line)
    return '\n'.join(out)


def walk_nav(node, labels, targets):
    if isinstance(node, list):
        for item in node:
            walk_nav(item, labels, targets)
    elif isinstance(node, dict):
        for k, v in node.items():
            labels.append(str(k))
            walk_nav(v, labels, targets)
    elif isinstance(node, str):
        targets.append(node)


def walk_nav_pages(node, pages):
    if isinstance(node, list):
        for item in node:
            walk_nav_pages(item, pages)
    elif isinstance(node, dict):
        for label, value in node.items():
            if isinstance(value, str):
                pages[value] = str(label)
            else:
                walk_nav_pages(value, pages)


class _MkDocsLoader(yaml.SafeLoader):
    """SafeLoader that tolerates MkDocs-only YAML tags such as !!python/name:."""


_MkDocsLoader.add_multi_constructor(
    'tag:yaml.org,2002:python/name:', lambda loader, suffix, node: None
)

cfg = yaml.load((ROOT / 'mkdocs.yml').read_text(encoding='utf-8'), Loader=_MkDocsLoader)
nav = cfg.get('nav', [])
labels, targets = [], []
walk_nav(nav, labels, targets)
nav_pages = {}
walk_nav_pages(nav, nav_pages)

# Navigation.
top_keys = [next(iter(x)) for x in nav if isinstance(x, dict)]
for domain in EXPECTED_DOMAINS + ['Yau Contest']:
    if domain not in top_keys:
        errors.append(f'Missing top navigation domain: {domain}')
for label in labels:
    if re.search(r'[\u4e00-\u9fff]', label) and label != '丘赛真题':
        errors.append(f'Navigation label is not English-only: {label}')

# Curriculum size: guard both bloat and accidental over-compression.
expected_groups = {
    'foundations', 'decision-learning', 'robotics-perception',
    'systems-simulation', 'safety-human-factors', 'yau-contest',
    'ams-computing',
}
# AMS Computing is an independent sub-site with its own writing/validation
# conventions (English headings, $ math). It is only checked for nav coverage,
# local links and valid assets here; its own scripts validate its content.
AMS_SUBSITE = DOCS / 'ams-computing'
content_dirs = {
    p.name for p in DOCS.iterdir()
    if p.is_dir() and p.name not in {'stylesheets', 'javascripts', 'assets', 'img', 'css', 'vendor'}
}
if content_dirs != expected_groups:
    errors.append(f'Top-level content directories mismatch: {sorted(content_dirs)}')

chapter_total = 0
chapter_counts = {}
for name in EXPECTED_SECTIONS:
    d = DOCS / SECTION_PATHS[name]
    if not (d / 'index.md').is_file():
        errors.append(f'Missing section overview: {name}/index.md')
        continue
    chapters = sorted(p for p in d.glob('*.md') if p.name != 'index.md')
    chapter_counts[name] = len(chapters)
    chapter_total += len(chapters)
    if not 4 <= len(chapters) <= 7:
        errors.append(f'{name}: expected a compact 4-7 chapter core, found {len(chapters)}')
if not 55 <= chapter_total <= 65:
    errors.append(f'Curriculum bloat/compression guard failed: {chapter_total} core chapters')

# Standalone Yau Contest — separate from the original 12-section curriculum.
yau = DOCS / 'yau-contest'
yau_files = sorted(p.name for p in yau.glob('*.md')) if yau.is_dir() else []
expected_yau = [
    'index.md', '00-proof-skills-notation.md', '01-matrix-norms-spectral.md',
    '02-svd-least-squares.md', '03-linear-iterations-power.md',
    '02-pseudoinverse-low-rank.md',
    '04-fixed-points-contractions.md', '05-newton-convergence.md',
    '06-stage-one-workbook.md',
]
if sorted(yau_files) != sorted(expected_yau):
    errors.append(f'Yau Contest Stage 1 files unexpected/missing: {yau_files}')
if not any(isinstance(item, dict) and 'Yau Contest' in item for item in nav):
    errors.append('Yau Contest must be a standalone top-level nav item')

# Navigation targets and orphan Markdown pages.
for target in targets:
    if not (DOCS / target).is_file():
        errors.append(f'NAV missing: {target}')
nav_paths = {Path(t).as_posix() for t in targets}
all_md = {p.relative_to(DOCS).as_posix() for p in DOCS.rglob('*.md')}
orphans = sorted(all_md - nav_paths)
if orphans:
    errors.append('Markdown pages missing from nav: ' + ', '.join(orphans))

link_re = re.compile(r'(!?)\[[^\]]*\]\(([^)]+)\)')
forbidden_headings = [
    '## Why it matters', '## Core ideas', '## Key theory',
    '## Representative methods', '## Worked example', '## Connections',
    '## Further Reading', '## Further Study', '## Learning path',
    '## 基本概念', '## 核心原理', '## 常用方法', '## 一个简单例子',
]

python_blocks = []
section_code_counts = {s: 0 for s in EXPECTED_SECTIONS}
section_image_counts = {s: 0 for s in EXPECTED_SECTIONS}

for p in DOCS.rglob('*.md'):
    if p.is_relative_to(AMS_SUBSITE):
        continue
    raw = p.read_text(encoding='utf-8')
    clean = strip_fences(raw)
    rel = p.relative_to(ROOT)

    h1 = re.search(r'^#\s+(.+?)\s*$', clean, flags=re.M)
    if not h1:
        errors.append(f'Missing page H1: {rel}')
    else:
        h1_text = re.sub(r'\s*\{[^}]*\}\s*$', '', h1.group(1)).strip()
        if re.search(r'[\u4e00-\u9fff]', h1_text) and not (
            p.name == '06-stage-one-workbook.md' and h1_text == '丘赛真题'
        ):
            errors.append(f'Page H1 must be English: {rel} -> {h1_text}')
        target = p.relative_to(DOCS).as_posix()
        if target in nav_pages and nav_pages[target] not in {'Home', 'Overview'} and h1_text != nav_pages[target]:
            errors.append(
                f'Page H1 does not match navigation label: {rel} -> '
                f'{h1_text!r} != {nav_pages[target]!r}'
            )

    for match in re.finditer(r'^(#{2,6})\s+(.+?)\s*$', clean, flags=re.M):
        heading_text = re.sub(r'\s*\{[^}]*\}\s*$', '', match.group(2)).strip()
        is_yau_problem_title = p.name == '06-stage-one-workbook.md' and match.group(1) == '##'
        if not is_yau_problem_title and not re.search(r'[\u4e00-\u9fff]', heading_text):
            errors.append(f'Subordinate heading must use Chinese: {rel} -> {match.group(0)}')

    direct_heading_pattern = re.compile(
        r'^(#{2,6})\s+.*(?:为什么|怎么|如何|什么是|到底|何时|是否|能否|忘了|'
        r'先看|先把|翻车|小结|自检|跑一遍|三句话|[？?]).*$',
        flags=re.M,
    )
    for match in direct_heading_pattern.finditer(clean):
        errors.append(f'Question/casual-style heading: {rel} -> {match.group(0)}')

    if p.is_relative_to(DOCS / 'yau-contest'):
        if re.search(r'^#{2,4}\s+.*\$', clean, flags=re.M):
            errors.append(f'Yau heading contains inline math and may render poorly: {rel}')
        theorem_lines = list(re.finditer(
            r'^\*\*[^\n]*(?:定理|命题|引理|推论)[^\n]*\*\*',
            clean,
            flags=re.M,
        ))
        for theorem_match in theorem_lines:
            following = clean[theorem_match.end():]
            next_boundary = re.search(
                r'^##\s+|^\*\*[^\n]*(?:定理|命题|引理|推论)[^\n]*\*\*',
                following,
                flags=re.M,
            )
            theorem_scope = following[:next_boundary.start()] if next_boundary else following
            if '??? proof' not in theorem_scope:
                summary = theorem_match.group(0)[:80]
                errors.append(f'Yau theorem has no collapsed proof: {rel} -> {summary}')
        if re.search(r'^\?\?\?\+\s+proof|^\?\?\?\s+proof[^\n]*\bopen\b', clean, flags=re.M):
            errors.append(f'Yau proof block must be closed by default: {rel}')
        for proof_match in re.finditer(r'^\?\?\?\s+proof[^\n]*$', clean, flags=re.M):
            tail = clean[proof_match.end():]
            first_content = next((line for line in tail.splitlines() if line.strip()), '')
            if not first_content.startswith('    '):
                errors.append(f'Yau proof block has no indented body: {rel}')
        if re.search(r'^\*\*证明[。.:：]', clean, flags=re.M):
            errors.append(f'Yau proof must use a collapsed proof block: {rel}')
        if p.name == '06-stage-one-workbook.md' and re.search(
            r'^###\s+(?:解答|必要性|充分性|最大模分量解法|精确解集|误差矩阵|'
            r'巴拿赫定理的条件|奇异值分解)(?:\s|$)',
            clean,
            flags=re.M,
        ):
            errors.append(f'Workbook solution must be inside a collapsed proof block: {rel}')
        for unused_term in ('QR decomposition', 'nuclear norm', 'Sobolev', 'BFGS'):
            if unused_term in clean and p.name != '06-stage-one-workbook.md':
                errors.append(f'Unused advanced term in Yau handbook ({unused_term}): {rel}')
        if p.name != 'index.md' and len(raw.splitlines()) < 250:
            errors.append(f'Yau theory chapter is not detailed enough: {rel}')

    for ch in raw:
        if ord(ch) < 32 and ch not in '\n\t':
            errors.append(f'Control character U+{ord(ch):04X}: {rel}')
            break
    if '\ufffd' in raw:
        errors.append(f'Unicode replacement character (encoding damage): {rel}')
    if '\t' in raw:
        errors.append(f'Tab character in Markdown (possible LaTeX corruption): {rel}')

    if len(re.findall(r'^\s*```', raw, flags=re.M)) % 2:
        errors.append(f'Unbalanced code fence: {rel}')
    if clean.count('$$') % 2:
        errors.append(f'Unbalanced display math $$: {rel}')
    inline_scan = clean.replace('$$', '')
    if len(re.findall(r'(?<!\\)\$', inline_scan)) % 2:
        errors.append(f'Unbalanced inline math $: {rel}')

    if re.search(r'(?:P|p|b|\\pi|\\mathbb\{P\}|\\mathbb\{E\})\([^\n)]*\\\|', clean):
        errors.append(f'Conditional math uses \\| instead of \\mid: {rel}')
    if re.search(r'\\\\(?:alpha|beta|gamma|theta|rho|pi|mathcal|mathbb|frac|sum|prod|nabla|left|right|begin|end)', clean):
        errors.append(f'Double-escaped LaTeX command: {rel}')
    for broken in ('heta', 'ho_t', 'arepsilon'):
        if re.search(rf'(?<![A-Za-z\\]){broken}', clean):
            errors.append(f'Possible damaged LaTeX token "{broken}": {rel}')

    if p.name != 'index.md' and p.parent != DOCS:
        for h in forbidden_headings:
            if h in raw:
                errors.append(f'Forbidden template heading {h!r}: {rel}')

        # Article-style guard: enough structure to explain a topic, but not a giant outline.
        h2_count = len(re.findall(r'^##\s+', raw, flags=re.M))
        if h2_count < 4:
            errors.append(f'Chapter is too outline-thin (only {h2_count} H2 sections): {rel}')
        is_archive = p.name == '06-stage-one-workbook.md'
        max_sections = 16
        if not is_archive and h2_count > max_sections:
            errors.append(f'Chapter is over-sectioned ({h2_count} H2 sections): {rel}')
        line_count = len(raw.splitlines())
        if line_count < 40:
            errors.append(f'Chapter is too short to explain the topic clearly ({line_count} lines): {rel}')
        # Yau proof chapters keep theorem statements and their collapsible,
        # prerequisite-complete proofs on the same page.
        max_lines = 1000 if p.is_relative_to(DOCS / 'yau-contest') else 700
        if not is_archive and line_count > max_lines:
            errors.append(f'Chapter is becoming encyclopedic ({line_count} lines): {rel}')

    # Do not repeat the same image in one article.
    local_images = [target.strip().split('#', 1)[0] for flag, target in link_re.findall(clean) if flag == '!']
    seen_images = set()
    for image in local_images:
        if image in seen_images:
            errors.append(f'Duplicate image in one article: {rel} -> {image}')
        seen_images.add(image)

    for _, target in link_re.findall(clean):
        target = target.strip().split('#', 1)[0]
        if not target or target.startswith(('http://', 'https://', 'mailto:', 'data:')):
            continue
        dest = (p.parent / target).resolve()
        if not dest.exists():
            errors.append(f'Broken local link: {rel} -> {target}')

    # Collect code/image density by subject section inside the navigation hierarchy.
    try:
        parts = p.relative_to(DOCS).parts
        section = parts[1] if len(parts) >= 2 and parts[0] in expected_groups else parts[0]
    except Exception:
        section = None
    if section in section_code_counts:
        section_code_counts[section] += len(re.findall(r'^```(?:python|bash|dockerfile|yaml|json|cpp)\s*$', raw, flags=re.M))
        section_image_counts[section] += len(re.findall(r'!\[[^\]]*\]\([^)]+\)', raw))
    for m in re.finditer(r'```python\s*\n(.*?)\n```', raw, flags=re.S):
        code = m.group(1)
        nonblank = sum(1 for line in code.splitlines() if line.strip())
        if nonblank > 45:
            errors.append(f'Python example is too long for a concept page ({nonblank} lines): {rel}')
        python_blocks.append((rel, code))

# Yau dependency order: later tools must not be used to establish earlier ones.
dependency_orders = {
    '01-matrix-norms-spectral.md': [
        '## 向量范数', '## 对称矩阵与谱定理', '## 正定性',
        '## 格拉姆矩阵', '## 诱导矩阵范数', '## 谱半径',
    ],
    '02-svd-least-squares.md': [
        '## 正交性与投影', '## 最小二乘问题', '## 奇异值分解',
    ],
    '02-pseudoinverse-low-rank.md': [
        '## 摩尔－彭若斯伪逆', '## 全部最小二乘解', '## 条件数',
        '## 正规方程的稳定性', '## 低秩逼近',
    ],
    '03-linear-iterations-power.md': [
        '## 定常矩阵迭代', '## 谱半径收敛判据', '## 矩阵分裂',
        '## 雅可比方法', '## 高斯－赛德尔方法', '## 理查森迭代',
        '## 幂法', '## 反幂法与位移',
    ],
    '04-fixed-points-contractions.md': [
        '## 度量空间与完备性', '## 自映射与压缩映射',
        '## 巴拿赫不动点定理', '## 误差上界', '## 向量压缩映射',
    ],
    '05-newton-convergence.md': [
        '## 收敛阶', '## 局部二次收敛定理', '## 重根',
        '## 割线法', '## 斯特芬森加速', '## 多元牛顿法',
    ],
}
for filename, headings in dependency_orders.items():
    raw = (yau / filename).read_text(encoding='utf-8')
    positions = [raw.find(heading) for heading in headings]
    if any(pos < 0 for pos in positions) or positions != sorted(positions):
        errors.append(f'Yau prerequisite order changed or is incomplete: {filename}')

# Validate Python syntax.
for rel, code in python_blocks:
    try:
        ast.parse(code)
    except SyntaxError as e:
        errors.append(f'Python syntax error in {rel}: {e.msg} line {e.lineno}')

# Visual set: rich but deliberately bounded.
diagram_files = list((DOCS / 'assets' / 'diagrams').glob('*.svg'))
diagram_refs = []
for p in DOCS.rglob('*.md'):
    if p.is_relative_to(AMS_SUBSITE):
        continue
    diagram_refs.extend(re.findall(r'assets/diagrams/([^)]+\.svg)', p.read_text(encoding='utf-8')))
for f in diagram_files:
    try:
        ET.parse(f)
    except ET.ParseError as e:
        errors.append(f'Invalid SVG XML: {f.relative_to(ROOT)}: {e}')
if not 40 <= len(diagram_files) <= 70:
    errors.append(f'Visual density guard expected 40-70 SVGs, found {len(diagram_files)}')
if len(set(diagram_refs)) != len(diagram_files):
    errors.append(f'Not every generated diagram is used: {len(set(diagram_refs))}/{len(diagram_files)} referenced')
for section, n in section_image_counts.items():
    if not 2 <= n <= 16:
        errors.append(f'{section}: image density out of range, found {n}')

# Code ownership (teaching edition): theory chapters walk a concept to a *runnable minimal
# experiment*, so each theory chapter may carry 0-2 executable demos; the bulk of executable
# engineering code still lives in the engineering sections.
for section in THEORY_SECTIONS:
    n = section_code_counts[section]
    if n > 2 * len(list((DOCS / SECTION_PATHS[section]).glob('*.md'))):
        errors.append(f'{section}: theory section carries too many executable code blocks ({n})')
if not 12 <= len(python_blocks) <= 150:
    errors.append(f'Python example density guard expected 12-150 blocks, found {len(python_blocks)}')
for section in ENGINEERING_SECTIONS:
    n = section_code_counts[section]
    if not 2 <= n <= 40:
        errors.append(f'{section}: engineering implementation-code density out of range, found {n} blocks')

# Execute focused numerical regressions. These catch valid Python that computes a
# mathematically wrong value, emits runtime warnings, or contradicts another chapter.
try:
    runpy.run_path(str(ROOT / 'scripts' / 'test_numeric_examples.py'), run_name='__main__')
except Exception as exc:
    errors.append(f'Numerical documentation regression failed: {exc}')

if errors:
    print('Documentation checks failed:')
    for e in errors:
        print(' -', e)
    sys.exit(1)

print(
    f'Documentation checks passed: 12 core sections + standalone Yau Contest, {chapter_total} core chapters, '
    f'{len(all_md)} Markdown pages, {len(diagram_files)} diagrams, '
    f'{len(python_blocks)} Python examples; theory chapters carry at most two runnable demos each.'
)
