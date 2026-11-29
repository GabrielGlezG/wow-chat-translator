# WoW Chat Translator v1.0.1 - Bidirectional Translation & Dual UI (ES / EN)

🚀 **Actualización Mayor v1.0.1**
Introduce soporte completo de traducción bidireccional (Español ⇄ Inglés), selector de idioma de interfaz en caliente (ES/EN) y una interfaz de Overlay más limpia y optimizada.

---

### 📦 Archivos incluidos en esta versión:

1. **`WoWChatTranslator-v1.0.1-Portable.zip`** *(376 MB)*
   - Aplicación de escritorio portable completa lista para usar.
   - Modelos neuronales locales cuantizados (**MarianMT int8**) integrados para traducción instantánea offline en CPU (20-40 ms).
   - **Cero configuración:** No requiere instalar Python ni registrar APIs.
   - Sincronizador del Addon en 1 clic dentro de la pestaña *Ajustes*.

2. **`ForeverChatLogger-v1.0.1.zip`** *(3.0 KB)*
   - Addon ligero para World of Warcraft en código Lua puro.
   - Mantiene `/chatlog` activo y vacía el buffer a disco cada 0.20s debounced ante cada mensaje recibido.
   - Compatible con 3.3.5a (WoW Forever / WotLK), Classic y Retail.

---

### ✨ Novedades de la versión 1.0.1:

- 🔄 **Traducción Bidireccional Completa:**
  - `ES ➔ EN`: Modo clásico para jugadores hispanohablantes (traduce chat entrante a español y salida con `Alt+T` a inglés).
  - `EN ➔ ES`: Diseñado para jugadores angloparlantes (traduce chat en español a inglés y salida con `Alt+T` a español con jerga).
  - `Auto ⇄`: Detección inteligente bidireccional automática.
- 🗣️ **Selector de Idioma de Interfaz (ES / EN):**
  - Cambia al vuelo el idioma del Overlay entre **Español** e **English** con un solo clic desde la pestaña *Ajustes* o desde la bandeja del sistema.
  - Traduce pestañas, filtros de canal (`Party`, `Whisper`, `Guild`, `Raid`, `Say`), botones, tooltips y avisos de estado sin reiniciar la aplicación.
- 🧹 **Interfaz Limpia y Optimizada:**
  - Se eliminaron botones innecesarios (*"Prueba"*, *"Copiar Último"*, *"Copiar Último Mensaje"*) para dejar más espacio al chat.
  - Se mantiene el botón de envío y copiado directo *"Traducir y Copiar"* y los chips de respuestas rápidas instantáneas.
- ⚡ **Addon con Aviso Inteligente:**
  - Al iniciar sesión en WoW, el addon muestra en el chat el estado de sincronización y enlace con la aplicación complementaria de escritorio.

---

### 🔐 Sumas de Verificación (SHA-256):
```
ddfff9e830420a1133f8db6344f90abeee1090eb33d4cc6493cd40ba6068eda6  WoWChatTranslator-v1.0.1-Portable.zip
3830e0e972ebb81ce68c13503640028a55ec103d5a2dd14c64e86e7c16cc3631  ForeverChatLogger-v1.0.1.zip
```
