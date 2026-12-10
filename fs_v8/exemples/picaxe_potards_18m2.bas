' Généré par Français'Script 10 — BASIC PICAXE
' Puce : PICAXE-18M2
' Les variables sont des nombres entiers de 0 à 65535.

#picaxe 18m2

' ── Noms utilisés ──
symbol v1 = w0
symbol v2 = w1
symbol v3 = w2

' ── Démarrage (une seule fois) ──
let v1 = 0
let v2 = 0
let v3 = 0

' ── Boucle principale (répétée sans fin) ──
main:
    readadc10 B.2, v1
    readadc10 B.3, v2
    readadc10 B.4, v3
    let w13 = v1 + v2
    let w13 = w13 + v3
    let w13 = w13 / 3
    sertxd("P1=", #v1, "  P2=", #v2, "  P3=", #v3, "  moyenne=", #w13, cr, lf)
    pause 500
    goto main
