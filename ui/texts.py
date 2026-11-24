"""On-screen text (Portuguese) for the user, kept in one place.

New screen text goes here instead of being scattered through the logic.
Older screens still carry their own text; they move here when touched.
"""

# technical stop (stop_tipo = "tecnico"), sidebar hints
STOP_CANDLES = ("quantos candles antes da entrada formam o stop. 1 = só o candle do sinal; "
                "a compra fica abaixo da menor mínima deles, a venda acima da maior máxima")
STOP_FOLGA = ("folga além do stop, em % da altura do conjunto de candles (máxima − mínima). "
              "Ex.: candles de 200 pts e 10% = 20 pts a mais. 0 = colado na mínima/máxima")

# technical stop: option, field labels, sheet labels, menu summary and search name
STOP_TECNICO = "Stop técnico (N candles)"
STOP_CANDLES_ROTULO = "Candles"
STOP_FOLGA_ROTULO = "Folga %"
FICHA_STOP_CANDLES = "stop · candles"
FICHA_STOP_FOLGA = "stop · folga %"
RESUMO_STOP_TECNICO = "stop técnico {candles} candles + {folga}%"
BUSCA_STOP_TECNICO = "técnico"

# category parameter (dropdown) with "minerar" ticked: every option is swept
ALL_OPTIONS = "todas as opções"
