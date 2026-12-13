' Généré par Français'Script 10 — BASIC PICAXE
' Puce : PICAXE-28X2
' Les variables sont des nombres entiers de 0 à 65535.

#picaxe 28x2

' ── Noms utilisés ──
symbol POT_ = A.0
symbol LED_PWM = C.2
symbol BOUTON = C.0
symbol LED = B.0
symbol allumee = w0
symbol avant = w1
symbol appui = w2

' ── Démarrage (une seule fois) ──
let adcsetup = %0000000000000001
let allumee = 0
let avant = 0
input BOUTON
output LED
pwmout pwmdiv16, LED_PWM, 124, 0
sertxd("PICAXE 28X2 prete", cr, lf)

' ── Boucle principale (répétée sans fin) ──
main:
    readadc10 0, w13    ' A.0 = canal ADC0
    let w13 = w13 * 10
    let w13 = w13 / 102
    let w13 = w13 max 100 * 125 / 25
    pwmduty LED_PWM, w13
    let appui = pinC.0
    if appui = 1 and avant = 0 then
        let w13 = 1 - allumee
        let allumee = w13
        if allumee = 1 then
            high LED
        else
            low LED
        endif
    endif
    let avant = appui
    pause 20
    goto main
