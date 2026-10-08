---
name: Cronobit
description: Time tracker para equipos de desarrollo, al lado de Jira. Sobrio, formal y sin distracciones.
colors:
  canvas: "#F6F7F9"
  surface: "#FFFFFF"
  surface-2: "#EEF0F3"
  border: "#E6E8EC"
  border-strong: "#D3D7DE"
  ink: "#161A22"
  ink-muted: "#586070"
  indigo: "#3A3DAF"
  indigo-deep: "#2F3294"
  indigo-wash: "#ECEDFB"
  amber: "#E39A1E"
  amber-ink: "#A35A06"
  green: "#17784E"
  red: "#C03434"
  red-deep: "#B42D2D"
  dark-canvas: "#0E1117"
  dark-surface: "#12151C"
  dark-surface-2: "#1A1F28"
  dark-border: "#262B35"
  dark-ink: "#EDEFF3"
  dark-ink-muted: "#98A0AE"
  dark-indigo: "#9DA2F5"
  dark-amber: "#E8A33A"
  dark-green: "#4CC38A"
  dark-red: "#F07B7B"
typography:
  clock:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "44px"
    fontWeight: 500
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.3
  web-body:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  heading:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.35
  body:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.4
  secondary:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.4
  label:
    fontFamily: "Public Sans Variable, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.3
rounded:
  sm: "6px"
  md: "8px"
  lg: "12px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "20px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.indigo}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.indigo-deep}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    height: "40px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
---

# Design System: Cronobit

## Overview

**Creative North Star: "La hoja de horas bien llevada"**

Cronobit se usa decenas de veces al día, al lado de Jira, por gente que está concentrada en otra cosa. Debe sentirse como una herramienta formal y confiable: limpia, ordenada, con el tiempo en grande y nada que compita por la atención. El carácter vive en los detalles precisos (cifras tabulares, un solo acento, líneas finas), no en decoración.

El equipo rechazó explícitamente las direcciones con cajas, píxeles o mundos temáticos (tableros de estación, tarjetas checadoras, mapas de metro) y la estética de plantilla genérica (crema + coral, Inter + gris pizarra, colores por defecto de Tailwind).

**Key Characteristics:**
- Neutros fríos y un solo acento índigo para la acción principal.
- Colores de estado con significado fijo: ámbar = en curso, verde = enviado a Jira, rojo = error.
- Una familia tipográfica (Public Sans) con cifras tabulares para el tiempo.
- Separación con líneas finas, no con tarjetas.
- Claro y oscuro como temas de primera clase.

## Colors

Restringida: neutros fríos ligeramente azulados, un índigo profundo para actuar y tres colores de estado.

### Primary
- **Índigo** (#3A3DAF; oscuro #9DA2F5): Iniciar/Parar, guardar, enviar, enlaces, selección y anillo de foco. Es el único color "de marca".

### Secondary
- **Ámbar** (#E39A1E punto/relleno, #A35A06 como texto; oscuro #E8A33A): timer en curso y pendiente de enviar. También el badge del ícono de la extensión.
- **Verde** (#17784E; oscuro #4CC38A): enviado a Jira, éxito, en línea.
- **Rojo** (#C03434; relleno destructivo #B42D2D; oscuro #F07B7B): error de sincronización y acciones destructivas.

### Neutral
- **Lienzo** (#F6F7F9 / #0E1117): fondo de la web.
- **Superficie** (#FFFFFF / #12151C): popup, side panel, áreas de contenido.
- **Superficie 2** (#EEF0F3 / #1A1F28): sidebar, barras, hover de filas.
- **Línea** (#E6E8EC / #262B35) y **Línea fuerte** (#D3D7DE / #353B47): divisores y bordes de inputs.
- **Tinta** (#161A22 / #EDEFF3) y **Tinta secundaria** (#586070 / #98A0AE).

### Named Rules
**The One Voice Rule.** El índigo solo marca acciones y selección; nunca decoración ni fondos grandes.
**The Amber Means Running Rule.** El ámbar aparece solo cuando hay un timer corriendo o algo pendiente de enviar.

## Typography

**Body Font:** Public Sans Variable (con system-ui, sans-serif)

**Character:** Una grotesca neutral y formal, pensada para servicios públicos: se lee bien a 12px y tiene cifras tabulares sólidas para el reloj.

### Hierarchy
- **Clock** (500, 44px, 1.1, -0.02em): el tiempo en curso en popup y side panel.
- **Title** (600, 24px, 1.25, -0.01em): título de página en la web.
- **Heading** (600, 15–16px): nombre de producto, títulos de sección.
- **Body** (400, 14px popup / 16px web, 1.4): texto general; prosa a 65ch máx.
- **Label** (500, 12px): etiquetas de sección («Hoy», «En curso»), estados de sincronización.

### Named Rules
**The Tabular Rule.** Toda duración y hora usa `tabular-nums` de la misma familia; nunca una monoespaciada.

## Layout

Escala de 4px. Popup de 360px con 20px de margen lateral; side panel fluido (mínimo 320px); web con contenido máximo de 1200px y barra superior. Secciones separadas por espacio y una línea fina; filas de lista de ~40px con divisor inferior. Más aire arriba de un título que abajo.

## Elevation & Depth

Plano por defecto. La profundidad se logra con la superficie 2 y líneas finas. La única sombra (`0 1px 2px rgb(16 18 24 / .06), 0 8px 24px rgb(16 18 24 / .08)`) es para elementos flotantes: popovers, menús y diálogos.

### Named Rules
**The Flat-By-Default Rule.** Nada tiene sombra en reposo salvo lo que flota sobre otra cosa.

## Shapes

Radios contenidos: 6px en controles pequeños, 8px en botones e inputs, 12px en contenedores. Sin píldoras salvo indicadores diminutos (el punto de estado de 6–7px).

## Components

### Buttons
- **Shape:** 8px.
- **Primary:** índigo con texto blanco (oscuro: índigo claro con texto casi negro), 600. `TimerButton` es el primario de ancho completo, 44px.
- **Hover / Focus:** hover a índigo profundo en 150ms; foco con anillo índigo de 2px y 2px de separación.
- **Secondary / Ghost:** superficie con borde fuerte / transparente; hover a superficie 2.

### Status (SyncBadge)
- Texto de 12px en el color del estado con un ícono lucide de 14px; sin fondo ni píldora.

### Cards / Containers
- Solo para contenido realmente aparte (diálogo, grupo de configuración): 12px, borde fino, sin sombra, 16px de padding. Nunca anidados.

### Inputs / Fields
- **Style:** borde fuerte de 1px, radio 8px, padding 10px 12px, superficie.
- **Focus:** anillo índigo; caret índigo.

### Timer Readout
- «En curso» con punto ámbar, la tarea en 15px/500, el reloj de 44px y una línea de metadatos en tinta secundaria. Sin timer: «Sin timer» y `0:00:00` en gris.

## Do's and Don'ts

### Do:
- **Do** separar listas y secciones con líneas finas (`#E6E8EC` / `#262B35`).
- **Do** usar el índigo solo para la acción principal, enlaces y selección.
- **Do** acompañar cada color de estado con ícono o texto.
- **Do** verificar contraste AA en ambos temas con `packages/ui/src/tokens.test.ts`.

### Don't:
- **Don't** usar tarjetas como estructura de página ni anidarlas.
- **Don't** usar degradados, glassmorphism, sombras de color, estética pixel/retro ni bordes laterales de color.
- **Don't** usar colores por defecto de Tailwind (`slate-*`, `indigo-600`, `emerald-500`…), Inter ni combinaciones crema + coral.
- **Don't** usar una fuente monoespaciada para el tiempo.
