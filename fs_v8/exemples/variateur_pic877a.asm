; Généré par Français'Script v9.1 — PIC16F877A à 4 MHz
; Code d'assemblage PIC16 (MPASM / gpasm) 
        LIST    p=16F877A
        #include <p16f877a.inc>
        ERRORLEVEL -302
        __CONFIG _CP_OFF & _CPD_OFF & _WDT_OFF & _PWRTE_ON & _BOREN_ON & _LVP_OFF & _WRT_OFF & _DEBUG_OFF & _XT_OSC

; ─── variables en RAM
v_centiemes            EQU H'20'
f_au_minuterie_t0      EQU H'21'
v_secondes             EQU H'22'
v_nouvelle_seconde     EQU H'23'
f_au_toujours_niveau   EQU H'24'
f_au_toujours_t0       EQU H'25'
f_au_toujours_t1       EQU H'26'
f_au_toujours_pourcent EQU H'27'
v_allumee              EQU H'28'
_DLY_L                 EQU H'29'
_DLY_H                 EQU H'2A'
_AT                    EQU H'2B'
_D1                    EQU H'2C'
_D2                    EQU H'2D'
_PP                    EQU H'2E'
_PA                    EQU H'2F'
_DV                    EQU H'30'
_DQ                    EQU H'31'
_DD                    EQU H'32'
_DS                    EQU H'33'
_MB                    EQU H'70'
_MA                    EQU H'71'
_SH_D                  EQU H'72'
_FL                    EQU H'73'
_W_SV                  EQU H'74'
_ST_SV                 EQU H'75'
_PC_SV                 EQU H'76'
_MR                    EQU H'77'

        ORG     0
        GOTO    _debut

        ORG     4
        MOVWF   _W_SV                   ; sauvegarde du contexte
        SWAPF   STATUS,W
        CLRF    STATUS                  ; banque 0
        MOVWF   _ST_SV
        MOVF    PCLATH,W
        MOVWF   _PC_SV
        CLRF    PCLATH
        BTFSS   INTCON,T0IF
        GOTO    it13
        MOVLW   D'100'                  ; 10 ms
        MOVWF   TMR0
        BCF     INTCON,T0IF
        CALL    f_au_minuterie
it13
        MOVF    _PC_SV,W                ; restauration du contexte
        MOVWF   PCLATH
        SWAPF   _ST_SV,W
        MOVWF   STATUS
        SWAPF   _W_SV,F
        SWAPF   _W_SV,W
        RETFIE  

_debut
        MOVLW   H'07'                   ; comparateurs coupés : broches numériques
        BCF     STATUS,RP1
        BSF     STATUS,RP0
        MOVWF   CMCON
        BCF     STATUS,RP1
        BCF     STATUS,RP0
        MOVLW   B'00001110'             ; ADCON1
        BCF     STATUS,RP1
        BSF     STATUS,RP0
        MOVWF   ADCON1
        BCF     STATUS,RP1
        BCF     STATUS,RP0
        CLRF    _SH_D
        CLRF    PORTD
        BCF     STATUS,RP1
        BSF     STATUS,RP0
        BCF     TRISD,0                 ; RD0 en sortie
        BSF     TRISC,7                 ; broche UART
        BSF     TRISC,6                 ; broche UART
        MOVLW   D'25'                   ; 9600 bauds
        MOVWF   SPBRG
        MOVLW   B'00100100'             ; TXEN, BRGH
        MOVWF   TXSTA
        BCF     STATUS,RP1
        BCF     STATUS,RP0
        MOVLW   B'10010000'             ; SPEN, CREN
        MOVWF   RCSTA
        MOVLW   B'01000101'             ; pull-ups PORTB, front montant
        BCF     STATUS,RP1
        BSF     STATUS,RP0
        MOVWF   OPTION_REG
        BCF     STATUS,RP1
        BCF     STATUS,RP0
        CLRF    v_allumee
        CLRF    v_centiemes
        CLRF    v_nouvelle_seconde
        CLRF    v_secondes
        MOVLW   D'100'
        MOVWF   TMR0
        MOVLW   B'00100000'
        MOVWF   INTCON
        CLRF    _FL
        CALL    f_au_demarrage
        BSF     _FL,0                   ; interruptions actives
        BSF     INTCON,GIE
_boucle
        CALL    f_au_toujours
        GOTO    _boucle

;--- fonction au_demarrage()
f_au_demarrage
        BCF     STATUS,RP1
        BSF     STATUS,RP0
        MOVLW   D'255'
        MOVWF   PR2
        BCF     TRISC,2
        BCF     STATUS,RP1
        BCF     STATUS,RP0
        CLRF    CCPR1L
        MOVLW   B'00001100'             ; CCP1 en mode PWM
        MOVWF   CCP1CON
        MOVLW   B'00000101'             ; Timer2 en marche
        MOVWF   T2CON
        MOVLW   H'56'                   ; 'V'
        CALL    _fs_tx
        MOVLW   H'61'                   ; 'a'
        CALL    _fs_tx
        MOVLW   H'72'                   ; 'r'
        CALL    _fs_tx
        MOVLW   H'69'                   ; 'i'
        CALL    _fs_tx
        MOVLW   H'61'                   ; 'a'
        CALL    _fs_tx
        MOVLW   H'74'                   ; 't'
        CALL    _fs_tx
        MOVLW   H'65'                   ; 'e'
        CALL    _fs_tx
        MOVLW   H'75'                   ; 'u'
        CALL    _fs_tx
        MOVLW   H'72'                   ; 'r'
        CALL    _fs_tx
        MOVLW   H'20'                   ; ' '
        CALL    _fs_tx
        MOVLW   H'70'                   ; 'p'
        CALL    _fs_tx
        MOVLW   H'72'                   ; 'r'
        CALL    _fs_tx
        MOVLW   H'C3'
        CALL    _fs_tx
        MOVLW   H'AA'
        CALL    _fs_tx
        MOVLW   H'74'                   ; 't'
        CALL    _fs_tx
        MOVLW   H'0D'
        CALL    _fs_tx
        MOVLW   H'0A'
        CALL    _fs_tx
        RETURN  

;--- fonction au_minuterie()
f_au_minuterie
        MOVF    v_centiemes,W
        MOVWF   f_au_minuterie_t0
        MOVLW   D'1'
        ADDWF   f_au_minuterie_t0,W
        MOVWF   v_centiemes
        MOVF    v_centiemes,W
        MOVWF   f_au_minuterie_t0
        MOVLW   D'100'
        XORWF   f_au_minuterie_t0,W
        MOVLW   1
        BTFSS   STATUS,Z
        MOVLW   0
        IORLW   0
        BTFSC   STATUS,Z
        GOTO    fsi2
        MOVLW   D'0'
        MOVWF   v_centiemes
        MOVF    v_secondes,W
        MOVWF   f_au_minuterie_t0
        MOVLW   D'1'
        ADDWF   f_au_minuterie_t0,W
        MOVWF   v_secondes
        MOVLW   D'1'
        MOVWF   v_nouvelle_seconde
fsi2
        RETURN  

;--- fonction au_toujours()
f_au_toujours
        MOVLW   D'0'
        CALL    _fs_adc
        MOVWF   f_au_toujours_niveau
        MOVF    f_au_toujours_niveau,W
        MOVWF   f_au_toujours_t1
        MOVLW   D'5'
        MOVWF   _MB
        MOVF    f_au_toujours_t1,W
        MOVWF   _MA
        CALL    _fs_div
        MOVWF   f_au_toujours_t0
        MOVLW   D'2'
        MOVWF   _MB
        MOVF    f_au_toujours_t0,W
        MOVWF   _MA
        CALL    _fs_mul
        MOVWF   f_au_toujours_pourcent
        MOVLW   D'100'
        MOVWF   f_au_toujours_t0
        MOVF    f_au_toujours_pourcent,W
        SUBWF   f_au_toujours_t0,W
        MOVLW   1
        BTFSC   STATUS,C
        MOVLW   0
        IORLW   0
        BTFSC   STATUS,Z
        GOTO    fsi4
        MOVLW   D'100'
        MOVWF   f_au_toujours_pourcent
fsi4
        MOVF    f_au_toujours_pourcent,W
        CALL    _fs_pwm
        MOVLW   0
        BTFSC   PORTB,1
        MOVLW   1
        MOVWF   f_au_toujours_t0
        MOVLW   D'0'
        XORWF   f_au_toujours_t0,W
        MOVLW   1
        BTFSS   STATUS,Z
        MOVLW   0
        IORLW   0
        BTFSC   STATUS,Z
        GOTO    fsi6
        MOVLW   D'1'
        MOVWF   f_au_toujours_t0
        MOVF    v_allumee,W
        SUBWF   f_au_toujours_t0,W      ; gauche - droite
        MOVWF   v_allumee
        MOVF    v_allumee,W
        MOVWF   f_au_toujours_t0
        MOVLW   D'1'
        XORWF   f_au_toujours_t0,W
        MOVLW   1
        BTFSS   STATUS,Z
        MOVLW   0
        IORLW   0
        BTFSC   STATUS,Z
        GOTO    sinon7
        BCF     INTCON,GIE
        BSF     _SH_D,0
        MOVF    _SH_D,W
        MOVWF   PORTD
        BTFSC   _FL,0
        BSF     INTCON,GIE
        GOTO    fsi8
sinon7
        BCF     INTCON,GIE
        BCF     _SH_D,0
        MOVF    _SH_D,W
        MOVWF   PORTD
        BTFSC   _FL,0
        BSF     INTCON,GIE
fsi8
tq9
        MOVLW   0
        BTFSC   PORTB,1
        MOVLW   1
        MOVWF   f_au_toujours_t0
        MOVLW   D'0'
        XORWF   f_au_toujours_t0,W
        MOVLW   1
        BTFSS   STATUS,Z
        MOVLW   0
        IORLW   0
        BTFSC   STATUS,Z
        GOTO    ftq10
        MOVLW   D'10'
        MOVWF   _DLY_L
        MOVLW   D'0'
        MOVWF   _DLY_H
        CALL    _fs_attendre
        GOTO    tq9
ftq10
fsi6
        MOVF    v_nouvelle_seconde,W
        MOVWF   f_au_toujours_t0
        MOVLW   D'1'
        XORWF   f_au_toujours_t0,W
        MOVLW   1
        BTFSS   STATUS,Z
        MOVLW   0
        IORLW   0
        BTFSC   STATUS,Z
        GOTO    fsi12
        MOVLW   D'0'
        MOVWF   v_nouvelle_seconde
        MOVLW   H'74'                   ; 't'
        CALL    _fs_tx
        MOVLW   H'3D'                   ; '='
        CALL    _fs_tx
        MOVF    v_secondes,W
        CALL    _fs_tx_dec
        MOVLW   H'20'                   ; ' '
        CALL    _fs_tx
        MOVLW   H'73'                   ; 's'
        CALL    _fs_tx
        MOVLW   H'20'                   ; ' '
        CALL    _fs_tx
        MOVLW   H'20'                   ; ' '
        CALL    _fs_tx
        MOVLW   H'6C'                   ; 'l'
        CALL    _fs_tx
        MOVLW   H'75'                   ; 'u'
        CALL    _fs_tx
        MOVLW   H'6D'                   ; 'm'
        CALL    _fs_tx
        MOVLW   H'69'                   ; 'i'
        CALL    _fs_tx
        MOVLW   H'6E'                   ; 'n'
        CALL    _fs_tx
        MOVLW   H'6F'                   ; 'o'
        CALL    _fs_tx
        MOVLW   H'73'                   ; 's'
        CALL    _fs_tx
        MOVLW   H'69'                   ; 'i'
        CALL    _fs_tx
        MOVLW   H'74'                   ; 't'
        CALL    _fs_tx
        MOVLW   H'C3'
        CALL    _fs_tx
        MOVLW   H'A9'
        CALL    _fs_tx
        MOVLW   H'3D'                   ; '='
        CALL    _fs_tx
        MOVF    f_au_toujours_pourcent,W
        CALL    _fs_tx_dec
        MOVLW   H'20'                   ; ' '
        CALL    _fs_tx
        MOVLW   H'25'                   ; '%'
        CALL    _fs_tx
        MOVLW   H'0D'
        CALL    _fs_tx
        MOVLW   H'0A'
        CALL    _fs_tx
fsi12
        RETURN  

_fs_adc
        ANDLW   H'07'                   ; canal AN0..AN7 → ADCON0
        MOVWF   _AT
        BCF     STATUS,C
        RLF     _AT,F
        RLF     _AT,F
        RLF     _AT,F
        MOVF    _AT,W
        IORLW   B'01000001'
        MOVWF   ADCON0
        MOVLW   D'8'                    ; acquisition ≥ 20 µs
        MOVWF   _AT
_adc_d
        DECFSZ  _AT,F
        GOTO    _adc_d
        BSF     ADCON0,GO
_adc_c
        BTFSC   ADCON0,GO
        GOTO    _adc_c
        MOVF    ADRESH,W                ; 8 bits de poids fort
        RETURN  

_fs_attendre
_att_b
        MOVF    _DLY_L,W                ; _DLY_H:_DLY_L millisecondes
        IORWF   _DLY_H,W
        BTFSC   STATUS,Z
        RETURN  
        CALL    _fs_1ms
        MOVLW   1
        SUBWF   _DLY_L,F
        BTFSS   STATUS,C
        DECF    _DLY_H,F
        GOTO    _att_b
_fs_1ms
        MOVLW   D'3'                    ; 1000 cycles au total
        MOVWF   _D1
_1ms_a
        MOVLW   D'108'
        MOVWF   _D2
_1ms_b
        DECFSZ  _D2,F
        GOTO    _1ms_b
        DECFSZ  _D1,F
        GOTO    _1ms_a
        NOP     
        RETURN  

_fs_div
        CLRF    _MR                     ; W = _MA / _MB, reste dans _MA
        MOVF    _MB,F
        BTFSC   STATUS,Z
        GOTO    _div_z                  ; division par zéro → 255
_div_b
        MOVF    _MB,W
        SUBWF   _MA,W
        BTFSS   STATUS,C
        GOTO    _div_f
        MOVWF   _MA
        INCF    _MR,F
        GOTO    _div_b
_div_z
        MOVLW   D'255'
        MOVWF   _MR
_div_f
        MOVF    _MR,W
        RETURN  

_fs_mul
        CLRF    _MR                     ; W = _MA × _MB (modulo 256)
_mul_b
        MOVF    _MB,F
        BTFSC   STATUS,Z
        GOTO    _mul_f
        BCF     STATUS,C
        RRF     _MB,F
        MOVF    _MA,W
        BTFSC   STATUS,C
        ADDWF   _MR,F
        BCF     STATUS,C
        RLF     _MA,F
        GOTO    _mul_b
_mul_f
        MOVF    _MR,W
        RETURN  

_fs_pwm
        MOVWF   _PP                     ; W % → CCPR1L ≈ W × 2,5625
        SUBLW   D'99'
        BTFSS   STATUS,C
        GOTO    _pwm_max
        MOVF    _PP,W
        MOVWF   _PA
        BCF     STATUS,C
        RLF     _PA,F                   ; × 2
        BCF     STATUS,C
        RRF     _PP,W                   ; ÷ 2
        ADDWF   _PA,F
        SWAPF   _PP,W                   ; ÷ 16
        ANDLW   H'0F'
        ADDWF   _PA,W
        MOVWF   CCPR1L
        RETURN  
_pwm_max
        MOVLW   D'255'
        MOVWF   CCPR1L
        RETURN  

_fs_tx
        BTFSS   PIR1,TXIF               ; attend que l'émetteur soit libre
        GOTO    _fs_tx
        MOVWF   TXREG
        RETURN  

_fs_tx_dec
        MOVWF   _DV                     ; W en décimal, sans zéros inutiles
        CLRF    _DS
        MOVLW   D'100'
        CALL    _dec_chiffre
        MOVLW   D'10'
        CALL    _dec_chiffre
        MOVF    _DV,W
        ADDLW   H'30'
        GOTO    _fs_tx
_dec_chiffre
        MOVWF   _DD
        CLRF    _DQ
_dec_b
        MOVF    _DD,W
        SUBWF   _DV,W
        BTFSS   STATUS,C
        GOTO    _dec_f
        MOVWF   _DV
        INCF    _DQ,F
        GOTO    _dec_b
_dec_f
        MOVF    _DQ,W
        IORWF   _DS,F                   ; déjà un chiffre écrit ?
        BTFSC   STATUS,Z
        RETURN                          ; zéro de tête : rien
        MOVF    _DQ,W
        ADDLW   H'30'
        GOTO    _fs_tx

        END
