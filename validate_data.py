#!/usr/bin/env python3
"""
Thai Study v62 Data & Library Integrity Validator (validate_data.py)
Separates:
  1) Structural validation (Thai Study core data + Library catalog & drama files + Play counts)
  2) Linguistic review candidates (read-only flags for human inspection; never auto-edited)
Usage: python3 validate_data.py [directory]
"""
import sys, os, re, json, ast

THAI_CHAR_RE = re.compile(r'[\u0E00-\u0E7F]')
HANGUL_RE = re.compile(r'[\uAC00-\uD7A3]')


def validate_library(base_dir, errors, warnings, linguistic_notes):
    lib_dir = os.path.join(base_dir, 'library')
    cat_path = os.path.join(lib_dir, 'data', 'catalog.js')
    if not os.path.exists(cat_path):
        return None

    with open(cat_path, 'r', encoding='utf-8') as f:
        cat_txt = f.read()

    m_main = re.search(r'window\.LIBRARY_CATALOG\s*=\s*(\[.*?\]);', cat_txt, re.S)
    m_rest = re.search(r'window\.LIBRARY_RESTRICTED_CATALOG\s*=\s*(\[.*?\]);', cat_txt, re.S)
    if not m_main:
        errors.append('library/data/catalog.js: window.LIBRARY_CATALOG missing')
        return None

    try:
        main_cat = json.loads(m_main.group(1))
    except Exception as e:
        errors.append(f'library/data/catalog.js: LIBRARY_CATALOG JSON parse error: {e}')
        return None

    rest_cat = []
    if m_rest:
        try:
            rest_cat = json.loads(m_rest.group(1))
        except Exception as e:
            errors.append(f'library/data/catalog.js: LIBRARY_RESTRICTED_CATALOG JSON parse error: {e}')

    all_cat = main_cat + rest_cat
    seen_drama_ids = set()
    cat_data_files = set()
    cat_cover_files = set()
    total_scenes = 0
    total_patterns = 0

    for entry in all_cat:
        cid = entry.get('id', '').strip()
        if not cid:
            errors.append('library/catalog.js: entry missing id')
            continue
        if cid in seen_drama_ids:
            errors.append(f'library/catalog.js: duplicate drama id "{cid}"')
        seen_drama_ids.add(cid)

        df = entry.get('dataFile', '')
        cv = entry.get('cover', '')
        df_path = os.path.normpath(os.path.join(lib_dir, df))
        cv_path = os.path.normpath(os.path.join(lib_dir, cv))
        if df:
            cat_data_files.add(os.path.basename(df))
        if cv:
            cat_cover_files.add(os.path.basename(cv))

        if not os.path.exists(cv_path):
            errors.append(f'library[{cid}]: missing cover file "{cv}"')
        if not os.path.exists(df_path):
            errors.append(f'library[{cid}]: missing data file "{df}"')
            continue

        with open(df_path, 'r', encoding='utf-8') as f:
            dtxt = f.read()
        dm = re.search(r'window\.DRAMA_DATA\[[\'"]([^\'"]+)[\'"]\]\s*=\s*(\{.*\})\s*;?\s*$', dtxt, re.S)
        if not dm:
            errors.append(f'library[{cid}]: failed to parse DRAMA_DATA object in {df}')
            continue
        reg_id = dm.group(1)
        try:
            obj = json.loads(dm.group(2))
        except Exception as e:
            errors.append(f'library[{cid}]: JSON parse error in {df}: {e}')
            continue

        if reg_id != cid or obj.get('id') != cid:
            errors.append(f'library[{cid}]: ID mismatch (catalog={cid}, key={reg_id}, obj.id={obj.get("id")})')

        scenes = obj.get('scenes', [])
        patterns = obj.get('patterns', [])
        episodes = obj.get('episodes', [])
        total_scenes += len(scenes)
        total_patterns += len(patterns)

        if entry.get('totalScenes') != len(scenes):
            errors.append(f'library[{cid}]: catalog totalScenes={entry.get("totalScenes")} != actual {len(scenes)}')
        if entry.get('totalPatterns') != len(patterns):
            errors.append(f'library[{cid}]: catalog totalPatterns={entry.get("totalPatterns")} != actual {len(patterns)}')

        pat_ids = set()
        for p in patterns:
            pid = str(p.get('id', '')).strip()
            if not pid:
                errors.append(f'library[{cid}]: pattern missing id')
            elif pid in pat_ids:
                errors.append(f'library[{cid}]: duplicate pattern id "{pid}"')
            pat_ids.add(pid)

        ep_parts = {}
        for ep in episodes:
            if isinstance(ep, dict):
                ep_parts[ep.get('ep')] = ep.get('parts')

        seen_scene_ids = set()
        seen_scene_sigs = {}
        for idx, s in enumerate(scenes):
            sid = s.get('id')
            if not sid:
                errors.append(f'library[{cid}]: scene #{idx} missing id')
            elif sid in seen_scene_ids:
                errors.append(f'library[{cid}]: duplicate scene id "{sid}"')
            else:
                seen_scene_ids.add(sid)

            for fld in ('th', 'ko', 'roman'):
                val = s.get(fld)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f'library[{cid}] scene {sid}: missing/empty "{fld}"')

            p_ref = s.get('p')
            if p_ref is None or not str(p_ref).strip():
                warnings.append(f'library[{cid}] scene {sid}: missing pattern reference "p"')
            elif str(p_ref).strip() not in pat_ids:
                errors.append(f'library[{cid}] scene {sid}: unknown pattern reference "{p_ref}"')

            ep_v = s.get('ep')
            part_v = s.get('part')
            if ep_v is None or (ep_parts and ep_v not in ep_parts):
                errors.append(f'library[{cid}] scene {sid}: invalid episode "{ep_v}"')
            else:
                max_p = ep_parts.get(ep_v)
                if isinstance(max_p, int) and isinstance(part_v, int) and (part_v < 1 or part_v > max_p):
                    errors.append(f'library[{cid}] scene {sid}: part {part_v} out of range 1..{max_p} for EP {ep_v}')

            sec = s.get('sec')
            end_sec = s.get('endSec') if 'endSec' in s else s.get('end')
            if sec is not None and (not isinstance(sec, (int, float)) or sec < 0):
                errors.append(f'library[{cid}] scene {sid}: invalid start time sec={sec!r}')
            if end_sec is not None:
                if not isinstance(end_sec, (int, float)) or end_sec < 0:
                    errors.append(f'library[{cid}] scene {sid}: invalid end time end={end_sec!r}')
                elif isinstance(sec, (int, float)) and end_sec <= sec:
                    errors.append(f'library[{cid}] scene {sid}: end ({end_sec}) <= start ({sec})')

            sig = (ep_v, part_v, sec, (s.get('th') or '').strip())
            if sig in seen_scene_sigs:
                warnings.append(f'library[{cid}]: duplicate scene content {sid} == {seen_scene_sigs[sig]}')
            else:
                seen_scene_sigs[sig] = sid

            rom = s.get('roman') or ''
            ko = s.get('ko') or ''
            if THAI_CHAR_RE.search(rom):
                linguistic_notes.append(f'library[{cid}] scene {sid}: Thai char left in roman -> "{rom[:60]}"')
            if ko.strip() and not HANGUL_RE.search(ko):
                linguistic_notes.append(f'library[{cid}] scene {sid}: ko lacks Hangul -> "{ko[:60]}"')

    data_dir = os.path.join(lib_dir, 'data')
    covers_dir = os.path.join(lib_dir, 'covers')
    if os.path.isdir(data_dir):
        orphans = set(os.listdir(data_dir)) - cat_data_files - {'catalog.js', 'words-dict.json'}
        for o in sorted(orphans):
            warnings.append(f'library/data: unreferenced file "{o}"')
    if os.path.isdir(covers_dir):
        orphans = set(os.listdir(covers_dir)) - cat_cover_files
        for o in sorted(orphans):
            warnings.append(f'library/covers: unreferenced file "{o}"')

    return {
        'dramas': len(all_cat),
        'main_dramas': len(main_cat),
        'restricted_dramas': len(rest_cat),
        'scenes': total_scenes,
        'patterns': total_patterns,
    }


def main(base_dir='.'):
    errors = []
    warnings = []
    linguistic_notes = []

    def read(fn):
        with open(os.path.join(base_dir, fn), 'r', encoding='utf-8') as f:
            return f.read()

    dw = read('data-words.js')
    ds = read('data-sentences.js')
    dg = read('data-grammar.js')
    ih = read('index.html')

    # 1. Raw word rows
    m1 = re.search(r'const wordRows=`\n(.*?)\n`;', dw, re.S)
    m2 = re.search(r'const extraRows=`\n(.*?)\n`;', dw, re.S)
    if not m1 or not m2:
        errors.append('data-words.js: wordRows or extraRows block missing')
        raw_lines = []
    else:
        raw_lines = [l for l in (m1.group(1) + '\n' + m2.group(1)).split('\n') if l.strip()]

    seen_words = {}
    word_set = set()
    for idx, line in enumerate(raw_lines, 1):
        parts = line.split('|')
        if len(parts) != 5:
            errors.append(f'data-words.js row {idx}: expected 5 columns, got {len(parts)} -> {line}')
            continue
        if any(not p.strip() for p in parts):
            errors.append(f'data-words.js row {idx}: empty field -> {line}')
        th, pr, rom, mn, cat = [p.strip() for p in parts]
        if th in seen_words:
            errors.append(f'data-words.js row {idx}: duplicate thai "{th}" (first at row {seen_words[th]})')
        else:
            seen_words[th] = idx
        word_set.add(th)

        if THAI_CHAR_RE.search(rom):
            linguistic_notes.append(f'data-words.js row {idx} ({th}): Thai char in roman "{rom}"')
        if THAI_CHAR_RE.search(pr):
            linguistic_notes.append(f'data-words.js row {idx} ({th}): Thai char in pron "{pr}"')
        if 'ประ' in th and re.search(r'(?<![a-zA-Zàáâǎ])pra-', rom, re.I):
            linguistic_notes.append(f'data-words.js row {idx} ({th}): pra- romanization "{rom}"')
        if 'พยา' in th and re.search(r'(?<![a-zA-Z])pha-yaa', rom, re.I):
            linguistic_notes.append(f'data-words.js row {idx} ({th}): pha-yaa romanization "{rom}"')
        if 'น้อย' in th and re.search(r'(?<![a-zA-Z])nói(?![a-zA-Z])', rom, re.I):
            linguistic_notes.append(f'data-words.js row {idx} ({th}): nói romanization "{rom}"')
        if 'พร้อม' in th and re.search(r'(?<![a-zA-Z])phróm(?![a-zA-Z])', rom, re.I):
            linguistic_notes.append(f'data-words.js row {idx} ({th}): phróm romanization "{rom}"')

    # 2. Sentences
    s_block = re.search(r'const sentences=\[\n(.*?)\n\]\.map', ds, re.S)
    sentences = []
    if not s_block:
        errors.append('data-sentences.js: sentences block missing')
    else:
        seen_s = set()
        for i, line in enumerate(s_block.group(1).strip().split('\n')):
            arr = ast.literal_eval(line.rstrip(','))
            if len(arr) != 8:
                errors.append(f'data-sentences.js idx {i}: expected 8 fields, got {len(arr)}')
            if any(not str(arr[k]).strip() for k in range(5)):
                errors.append(f'data-sentences.js idx {i}: empty core field -> {arr[0]}')
            th, pr, rom = str(arr[0]).strip(), str(arr[1]), str(arr[2])
            if th in seen_s:
                errors.append(f'data-sentences.js idx {i}: duplicate sentence "{th}"')
            seen_s.add(th)
            sentences.append(arr)
            if THAI_CHAR_RE.search(rom):
                linguistic_notes.append(f'data-sentences.js idx {i}: Thai char in roman "{rom[:60]}"')
            if THAI_CHAR_RE.search(pr):
                linguistic_notes.append(f'data-sentences.js idx {i}: Thai char in pron "{pr[:60]}"')
            if 'พยา' in th and re.search(r'(?<![a-zA-Z])pha-yaa', rom, re.I):
                linguistic_notes.append(f'data-sentences.js idx {i}: pha-yaa romanization')
            if 'พร้อม' in th and re.search(r'(?<![a-zA-Z])phróm(?![a-zA-Z])', rom, re.I):
                linguistic_notes.append(f'data-sentences.js idx {i}: phróm romanization')

    # 3. Grammar items
    g_items = json.loads(re.search(r'const grammarItems=(\[.*\]);', dg, re.S).group(1))
    classifiers = ['แก้ว','ตัว','เล่ม','ดอก','ใบ','ชิ้น','อัน','คน','คู่','แท่ง','เส้น','ต้น','แผ่น','ซอง','ถ้วย','ขวด','เม็ด','แผง','ผืน','ฟอง']
    for i, g in enumerate(g_items):
        for k in ['cat','type','q','sub','a','full','pron','roman','why']:
            if not str(g.get(k, '')).strip():
                errors.append(f'data-grammar.js idx {i}: empty field "{k}"')
        opts = g.get('opts', [])
        if g.get('a') not in opts:
            errors.append(f'data-grammar.js idx {i}: answer "{g.get("a")}" not in opts')
        if len(opts) != len(set(opts)):
            errors.append(f'data-grammar.js idx {i}: duplicate options {opts}')
        if g.get('type') == '어순 고르기':
            for opt in opts:
                if opt != g.get('a') and any(opt.endswith(clf + 'หนึ่ง') for clf in classifiers):
                    errors.append(f'data-grammar.js idx {i}: valid alternative order "{opt}" used as distractor')
        rom = str(g.get('roman', ''))
        if THAI_CHAR_RE.search(rom):
            linguistic_notes.append(f'data-grammar.js idx {i}: Thai char in roman "{rom[:60]}"')
        if 'พยา' in str(g.get('full', '')) and re.search(r'(?<![a-zA-Z])pha-yaa', rom, re.I):
            linguistic_notes.append(f'data-grammar.js idx {i}: pha-yaa romanization')

    # 4. wordThemes, _antPairs, _wordSentMap, _relMap
    wt = json.loads(re.search(r'const wordThemes=(\{.*?\});', dw, re.S).group(1))
    ap = json.loads(re.search(r'const _antPairs=(\[.*?\]);', dw, re.S).group(1))
    wsm = json.loads(re.search(r'const _wordSentMap=(\{.*?\});', dw, re.S).group(1))
    rm = json.loads(re.search(r'const _relMap=(\{.*?\});', dw, re.S).group(1))

    for theme, arr in wt.items():
        for w in arr:
            if w not in word_set:
                errors.append(f'wordThemes["{theme}"]: missing word "{w}"')
    for a, b in ap:
        if a not in word_set or b not in word_set:
            errors.append(f'_antPairs: missing word in [{a}, {b}]')
    for w, idxs in wsm.items():
        if w not in word_set:
            errors.append(f'_wordSentMap: missing word "{w}"')
        for idx in idxs:
            if idx < 0 or idx >= len(sentences):
                errors.append(f'_wordSentMap["{w}"]: out-of-range sentence idx {idx}')
    for k, vs in rm.items():
        if k not in word_set:
            errors.append(f'_relMap key: missing word "{k}"')
        for v in vs:
            if v not in word_set:
                errors.append(f'_relMap["{k}"]: missing target word "{v}"')

    # 5. Sentence pattern keys & non-naive grammar alignment
    cp = json.loads(re.search(r'const corePatterns=(\[.*?\]);', ih, re.S).group(1))
    cp_keys = {p['key'] for p in cp}

    pat_rules = {
        'dont_ya': lambda th: bool(re.search(r'อย่า(?!ง)', th)),
        'prog_yu': lambda th: bool(re.search(r'กำลัง(?!กาย|ใจ|ดี)', th)),
        'must_tong': lambda th: bool(re.search(r'(?<!ไม่)ต้อง(?!การ)', th)),
        'not_need': lambda th: 'ไม่ต้อง' in th,
        'try_long': lambda th: 'ลอง' in th and 'ห้องลอง' not in th,
        'want_yak': lambda th: 'อยาก' in th,
        'can_dai': lambda th: 'ได้' in th,
        'comp_kwa': lambda th: 'กว่า' in th,
        'super_sut': lambda th: 'ที่สุด' in th,
        'give_hai': lambda th: 'ให้' in th,
        'past_laeo': lambda th: ('แล้ว' in th or 'ละ' in th),
        'exp_khoei': lambda th: 'เคย' in th,
        'ask_ruyang': lambda th: 'หรือยัง' in th,
        'cond_tha': lambda th: ('ถ้า' in th or 'หาก' in th),
        'reason_phro': lambda th: 'เพราะ' in th,
        'rel_thi': lambda th: 'ที่' in th,
        'keep_wai': lambda th: 'ไว้' in th,
        'change_pen': lambda th: ('เปลี่ยน' in th and 'เป็น' in th),
        'just_phoeng': lambda th: 'เพิ่ง' in th,
        'not_khoi': lambda th: 'ไม่ค่อย' in th,
        'should_khuan': lambda th: 'ควร' in th,
        'prob_naaja': lambda th: ('น่าจะ' in th or 'อาจจะ' in th),
        'so_koloey': lambda th: ('ก็เลย' in th or 'เลย' in th),
        'cause_thamhai': lambda th: ('ทำให้' in th or ('ทำ' in th and 'ให้' in th)),
        'pass_thuk': lambda th: ('ถูก' in th or 'โดน' in th),
        'even_thungmae': lambda th: ('ถึงแม้' in th or 'แม้ว่า' in th or 'ถึงจะ' in th),
        'more_ying': lambda th: 'ยิ่ง' in th,
        'nomatter_maiwa': lambda th: 'ไม่ว่า' in th,
        'any_kodai': lambda th: 'ก็ได้' in th,
        'lets_kan': lambda th: ('กันเถอะ' in th or 'กันไหม' in th),
        'or_ruplao': lambda th: 'หรือเปล่า' in th,
        'too_koenpai': lambda th: ('เกินไป' in th or 'ไปหน่อย' in th or 'ไปนิดหน่อย' in th),
        'before_after': lambda th: ('ก่อน' in th or 'หลัง' in th),
        'forbid_haam': lambda th: 'ห้าม' in th,
        'so_that_jadai': lambda th: 'จะได้' in th,
        'until_jon': lambda th: 'จน' in th,
        'res_comp': lambda th: any(k in th for k in ['ออก','หมด','ไหว','ทัน','เจอ','จบ','หลับ','เห็น']),
        'dir_comp': lambda th: ('ขึ้น' in th or 'ลง' in th),
        'naa_adj': lambda th: 'น่า' in th,
        'pho_ko': lambda th: ('พอ' in th and 'ก็' in th),
        'phloe_v': lambda th: 'เผลอ' in th,
        'colloq_end': lambda th: any(k in th for k in ['มั้ง','เนอะ','ล่ะ']),
        'req_please': lambda th: 'ขอ' in th,
        'chûai_req': lambda th: 'ช่วย' in th,
    }

    for i, s in enumerate(sentences):
        th, pr, ro, mn, voc, gram, cat, pat = s
        if pat and pat not in cp_keys:
            errors.append(f'sentences[{i}]: unknown pattern key "{pat}"')
        elif pat and pat in pat_rules and not pat_rules[pat](th):
            errors.append(f'sentences[{i}]: pattern "{pat}" does not match "{th}"')
        if 'กำลัง +' in gram and not re.search(r'กำลัง(?!กาย|ใจ|ดี)', th):
            errors.append(f'sentences[{i}]: gram mentions กำลัง + but "{th}" lacks progressive กำลัง')
        if 'อย่า +' in gram and not re.search(r'อย่า(?!ง)', th):
            errors.append(f'sentences[{i}]: gram mentions อย่า + but "{th}" lacks อย่า')
        if 'ลอง +' in gram and 'ห้องลอง' in th:
            errors.append(f'sentences[{i}]: gram mentions ลอง + on ห้องลองเสื้อ ("{th}")')

    # 6. Play integrity check (if play/index.html exists)
    play_path = os.path.join(base_dir, 'play', 'index.html')
    play_stats = None
    if os.path.exists(play_path):
        with open(play_path, 'r', encoding='utf-8') as f:
            ptxt = f.read()
        m_mp = re.search(r'const MP_GROUPS=(\[.*?\]);', ptxt)
        m_sm = re.search(r'const SENT_META=(\[.*?\]);', ptxt)
        m_dp = re.search(r'const DLG_PAIRS\s*=\s*(\[.*?\]);', ptxt, re.S)
        if m_mp and m_sm and m_dp:
            mp_g = json.loads(m_mp.group(1))
            sm_a = json.loads(m_sm.group(1))
            dp_a = json.loads(m_dp.group(1))
            if len(sm_a) != len(sentences):
                errors.append(f'play/index.html: SENT_META len ({len(sm_a)}) != sentences len ({len(sentences)})')
            for idx, m in enumerate(sm_a[:len(sentences)]):
                if ''.join(m[0]).replace(' ', '') != sentences[idx][0].replace(' ', ''):
                    errors.append(f'play/index.html: SENT_META[{idx}] text mismatch')
            for g in mp_g:
                for wi in g[2]:
                    if wi < 0 or wi >= len(raw_lines):
                        errors.append(f'play/index.html: MP_GROUPS "{g[0]}" out-of-range word idx {wi}')
            for a, b in dp_a:
                if a < 0 or a >= len(sentences) or b < 0 or b >= len(sentences):
                    errors.append(f'play/index.html: DLG_PAIRS [{a},{b}] out-of-range')
            play_stats = {'mp_sets': len(mp_g), 'sent_meta': len(sm_a), 'dlg_pairs': len(dp_a)}

    # 7. Library structural & linguistic audit
    lib_stats = validate_library(base_dir, errors, warnings, linguistic_notes)

    print('=== Thai Study v62 Structural & Linguistic Validation Report ===')
    print(f'Raw word rows:       {len(raw_lines)} (unique: {len(word_set)})')
    print(f'Word->Sent links:    {len(wsm)} words mapped')
    print(f'Sentences:           {len(sentences)}')
    print(f'Grammar items:       {len(g_items)}')
    print(f'Core patterns:       {len(cp_keys)}')
    if play_stats:
        print(f'Thai Play:           {play_stats["mp_sets"]} MP sets · {play_stats["sent_meta"]} SENT_META · {play_stats["dlg_pairs"]} DLG_PAIRS')
    if lib_stats:
        print(f'Library dramas:      {lib_stats["dramas"]} (main: {lib_stats["main_dramas"]}, restricted: {lib_stats["restricted_dramas"]})')
        print(f'Library scenes:      {lib_stats["scenes"]}')
        print(f'Library patterns:    {lib_stats["patterns"]}')
    print(f'Structural errors:   {len(errors)}')
    print(f'Structural warnings: {len(warnings)}')
    print(f'Linguistic review:   {len(linguistic_notes)} (manual-check candidates, not auto-modified)')
    for e in errors:
        print('  [ERROR]', e)
    for w in warnings:
        print('  [WARN] ', w)
    if linguistic_notes:
        print('--- Linguistic Review Candidates ---')
        for n in linguistic_notes[:30]:
            print('  [REVIEW]', n)
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))
