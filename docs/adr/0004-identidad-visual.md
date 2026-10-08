# ADR 0004 — Nueva identidad visual: sobria y formal

- **Estado:** aceptado (reemplaza la paleta y la tipografía de ADR 0003)
- **Fecha:** 2026-10-06

## Contexto
La identidad inicial (fondo crema, coral, azul noche, Inter + JetBrains Mono) se veía genérica, como una plantilla más. Se exploraron direcciones visuales tratando a Cronobit como herramienta de trabajo (prioridad: escanear rápido, consistencia, cero distracción). El equipo descartó las direcciones temáticas (tablero de estación, tarjeta checadora, mapa de metro) y pidió algo **formal, limpio y sin distracciones**. Comparó tres paletas sobrias y una propuesta basada en los colores por defecto de Tailwind; eligió una versión propia de esa idea.

## Decisión
- **Paleta restringida:** neutros fríos, un solo acento índigo `#3A3DAF` (oscuro `#9DA2F5`) para la acción principal y colores de estado con significado fijo: ámbar = en curso / pendiente, verde = enviado a Jira, rojo = error. Valores propios, no los de Tailwind.
- **Tipografía única:** Public Sans (variable, empaquetada). Las duraciones usan sus cifras tabulares; se elimina JetBrains Mono.
- **Estructura:** líneas finas en lugar de tarjetas; estados como texto + ícono, sin píldoras.
- **Componentes:** `TimerButton` pasa a ser un botón de ancho completo sin duración; nuevo `TimerReadout` muestra el reloj grande y el estado «En curso».
- **Ícono:** disco índigo con dos manecillas; variante activa con punto ámbar. El badge del ícono de la extensión pasa a ámbar.
- Fuentes de verdad: `DESIGN.md` y `packages/ui/src/tokens.css`.

## Consecuencias
- El contraste AA de todos los pares de texto se sigue verificando en `tokens.test.ts`.
- Cualquier pantalla nueva sigue `DESIGN.md`.
