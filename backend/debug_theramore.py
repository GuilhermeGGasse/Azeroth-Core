from pathlib import Path
import mwparserfromhell

content = Path("theramore-isle-6957099.wikitext").read_text(
    encoding="utf-8"
)

code = mwparserfromhell.parse(content)

print("Tamanho original:", len(content))

refs = [
    tag for tag in code.filter_tags(recursive=True)
    if str(tag.tag).strip().casefold() == "ref"
]

print("Referências encontradas:", len(refs))

for index, ref in enumerate(refs):
    ref_content = str(ref.contents or "")

    if len(ref_content) > 1000:
        print(f"\nREF SUSPEITA #{index}")
        print("Tamanho:", len(ref_content))
        print("Início:", repr(ref_content[:300]))
        print("Fim:", repr(ref_content[-300:]))

ref = refs[6]

print("\n--- DIAGNÓSTICO DA REF #6 ---")
print("Versão mwparserfromhell:", mwparserfromhell.__version__)
print("Tag:", repr(str(ref.tag)))
print("Fechamento:", repr(str(ref.closing_tag)))
print("Self closing:", ref.self_closing)
print("Início do conteúdo:", repr(str(ref.contents)[:500]))

raw_closing = content.find("</ref>", content.find("My kingdom"))
print("\nPosição do fechamento original:", raw_closing)
print("Trecho original:", repr(content[raw_closing - 100:raw_closing + 100]))

print("\n--- CONTEXTO DAS REFERÊNCIAS ---")

for i in range(4, 8):
    ref = refs[i]

    print(f"\nREF #{i}")
    print("Tag:", repr(str(ref.tag)))
    print("Atributos:", repr(ref._attrs))
    print("Conteúdo inicial:", repr(str(ref.contents)[:200]))
    print("Estrutura:", repr(str(ref)[:300]))

print("\n--- TAGS REF ANTES DA POSIÇÃO 1832 ---")

import re

for match in re.finditer(r"</?ref\b[^>]*>", content[:1832], re.IGNORECASE):
    print(match.start(), repr(match.group()))

print("\n--- TRECHO ORIGINAL ---")
print(repr(content[1600:2000]))

print("\n--- TESTES DE RECORTE ---")

ranges = [
    (1776, 1838),
    (1700, 1900),
    (1600, 2000),
]

for start, end in ranges:
    snippet = content[start:end]
    parsed = mwparserfromhell.parse(snippet)

    found = [
        tag for tag in parsed.filter_tags(recursive=True)
        if str(tag.tag).strip().casefold() == "ref"
    ]

    print(f"\nRecorte {start}:{end}")
    print("Conteúdo:", repr(snippet))
    print("Referências:", len(found))

    for tag in found:
        print("Tamanho:", len(str(tag.contents or "")))
        print("Estrutura:", repr(str(tag)[:250]))

print("\n--- TESTE DE PARSING PROGRESSIVO ---")

for end in [1800, 1838, 2000, 3000, 5000, 10000, 20000, 30000, 49699]:
    parsed = mwparserfromhell.parse(content[:end])

    parsed_refs = [
        tag for tag in parsed.filter_tags(recursive=True)
        if str(tag.tag).strip().casefold() == "ref"
    ]

    suspicious = [
        (i, len(str(tag.contents or "")))
        for i, tag in enumerate(parsed_refs)
        if len(str(tag.contents or "")) > 1000
    ]

    print(f"Até {end}: {len(parsed_refs)} refs | Suspeitas: {suspicious}")

print("\n--- BUSCA PRECISA DA TRANSIÇÃO ---")

for end in range(30000, 30401, 10):
    parsed = mwparserfromhell.parse(content[:end])
    found = [
        ref for ref in parsed.filter_tags()
        if str(ref.tag).lower() == "ref"
        and len(str(ref.contents)) > 1000
    ]

    if found:
        print(f"Primeiro limite suspeito: {end}")
        print("Últimos 200 caracteres do prefixo:")
        print(repr(content[end-200:end]))
        break

print("\n--- CONTEXTO DA TRANSIÇÃO ---")

print(content[29800:30400])

print("\n--- CARACTERES ESTRUTURAIS ---")

import re

pattern = r"<[^>]+>|{{|}}|\[\[|\]\]|<!--|-->"

for match in re.finditer(pattern, content[29800:30400]):
    position = 29800 + match.start()
    print(position, repr(match.group()))

print("\n--- INTERIOR DA REF SUSPEITA ---")

suspect = max(refs, key=lambda ref: len(str(ref.contents)))

print("Tag:", suspect.tag)
print("Tamanho:", len(str(suspect.contents)))
print("Início:", repr(str(suspect.contents)[:200]))
print("Final:", repr(str(suspect.contents)[-500:]))