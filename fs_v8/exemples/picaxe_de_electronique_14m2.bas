' Généré par Français'Script 10 — BASIC PICAXE
' Puce : PICAXE-14M2
' Les variables sont des nombres entiers de 0 à 65535.

#picaxe 14m2

' ── Noms utilisés ──
symbol BOUTON = C.3
symbol face = w0
symbol montrer_n = w1
symbol tour = w2
symbol hasard = w3

' ── Démarrage (une seule fois) ──
let face = 1
input BOUTON
let montrer_n = face
gosub montrer

' ── Boucle principale (répétée sans fin) ──
main:
    random hasard
    let w13 = pinC.3
    if w13 = 1 then
        for tour = 1 to 8
            random hasard
            let face = hasard // 6 + 1
            let montrer_n = face
            gosub montrer
            pause 60
        next tour
        sertxd("Face : ", #face, cr, lf)
        tantque_1:
            let w13 = pinC.3
            if w13 = 1 then faire_2
            goto fin_tantque_3
            faire_2:
            pause 10
            goto tantque_1
        fin_tantque_3:
    endif
    goto main

' ── Fonction tout_eteindre() ──
tout_eteindre:
    low B.1
    low B.2
    low B.3
    low B.4
    low B.5
    low C.0
    low C.1
    return

' ── Fonction montrer(n) ──
montrer:
    gosub tout_eteindre
    if montrer_n = 1 or montrer_n = 3 or montrer_n = 5 then
        high B.4
    endif
    if montrer_n >= 2 then
        high B.1
        high C.1
    endif
    if montrer_n >= 4 then
        high B.2
        high C.0
    endif
    if montrer_n = 6 then
        high B.3
        high B.5
    endif
    return
