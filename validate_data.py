#!/usr/bin/env python3
"""
Thai Study v40 Data Integrity Validator (validate_data.py)
Checks raw word rows, grammar items, sentences, themes, relations, and pattern alignment
without relying on deduplicated JS arrays or naive substring matching.
Usage: python3 validate_data.py [directory]
"""
import sys, os, re, json, ast

def main(base_dir='.'):
    errors = []
    warnings = []

    def read(fn):
        with open(os.path.join(base_dir, fn), 'r', encoding='utf-8') as f:
            return f.read()

    dw = read('data-words.js')
    ds = read('data-sentences.js')
    dg = read('data-grammar.js')
    ih = read('index.html')

    # 1. Raw word rows (before JS deduplication)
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
        th = parts[0].strip()
        if th in seen_words:
            errors.append(f'data-words.js row {idx}: duplicate thai "{th}" (first at row {seen_words[th]})')
        else:
            seen_words[th] = idx
        word_set.add(th)

    # 2. Sentences
    s_block = re.search(r'const sentences=\[\n(.*?)\n\]\.map', ds, re.S)
    sentences = []
    if not s_block:
        errors.append('data-sentences.js: sentences block missing')
    else:
        for i, line in enumerate(s_block.group(1).strip().split('\n')):
            arr = ast.literal_eval(line.rstrip(','))
            if len(arr) != 8:
                errors.append(f'data-sentences.js idx {i}: expected 8 fields, got {len(arr)}')
            if any(not str(arr[k]).strip() for k in range(5)):
                errors.append(f'data-sentences.js idx {i}: empty core field -> {arr[0]}')
            sentences.append(arr)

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

    print('=== Thai Study v40 Data Validation Report ===')
    print(f'Raw word rows:    {len(raw_lines)} (unique: {len(word_set)})')
    print(f'Sentences:        {len(sentences)}')
    print(f'Grammar items:    {len(g_items)}')
    print(f'Core patterns:    {len(cp_keys)}')
    print(f'Errors found:     {len(errors)}')
    print(f'Warnings:         {len(warnings)}')
    for e in errors:
        print('  [ERROR]', e)
    for w in warnings:
        print('  [WARN] ', w)
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))
