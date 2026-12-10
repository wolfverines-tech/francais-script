' Généré par Français'Script 10 — BASIC PICAXE
' Puce : PICAXE-18M2
' Les variables sont des nombres entiers de 0 à 65535.

#picaxe 18m2

' ── Noms utilisés ──
symbol ROUGE = B.0
symbol ORANGE = B.1
symbol VERT = B.2
symbol etape = w0

' ── Démarrage (une seule fois) ──
let etape = 0

' ── Boucle principale (répétée sans fin) ──
main:
    gosub tout_eteindre
    if etape = 0 then
        high ROUGE
        pause 3000
    elseif etape = 1 then
        high VERT
        pause 3000
    else
        high ORANGE
        pause 1000
    endif
    let etape = etape + 1
    if etape > 2 then
        let etape = 0
    endif
    goto main

' ── Fonction tout_eteindre() ──
tout_eteindre:
    low ROUGE
    low ORANGE
    low VERT
    return
