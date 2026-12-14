# fclean

`fclean` es un script para liberar espacio del home de 42.

## Primer uso e instalación recomendada

Descarga el archivo `fclean` en `~/.config/fclean/`:

```bash
wget -P ~/.config/fclean https://raw.githubusercontent.com/Aimarr201/fclean/main/fclean
```

Para el uso habitual, se recomienda usar `--install`. Esto añade el alias `fclean` a la terminal actual y activa `--clean` cada inicio de sesión.

```zsh
source ~/.config/fclean/fclean --install
```


> [!NOTE]
> Si ejecutaste `--install` desde otro directorio o un repositorio clonado, ya puedes borrar esa carpeta original porque el script queda guardado en `~/.config/fclean/fclean`.

## Uso sin inicio automático

Para añadir solo el alias:

```zsh
source ~/.config/fclean/fclean --alias
```

> [!NOTE]
> Si estás en la carpeta de una descarga o de un clon, usa `source ./fclean --alias`. El script retira la descarga o el clon oficial recién creado una vez que verifica la copia instalada. Conserva los repositorios con cambios locales.

Para ejecutar la limpieza en cualquier momento:

```zsh
fclean --clean
```

## Qué hace

| Opción | Qué hace |
| --- | --- |
| `--dry-run` | Sin borrar ni mover archivos, estima cuánto limpiaría en el home y en `sgoinfre`, y cuánto espacio liberarían en el home las migraciones opcionales. Las dos cifras pueden solaparse. |
| `--clean` | Limpia cachés, extensiones obsoletas, papelera y venvs inactivos de proyectos. |
| `--fclean` | Limpia cachés, extensiones obsoletas, papelera y venvs de proyectos. Antes de borrar uno protegido, pide confirmación. |
| `--keep [ruta]` | Protege los venvs del proyecto indicado o sin argumentos el proyecto actual. |
| `--unkeep [ruta]` | Retira la protección del proyecto indicado o sin argumentos el proyecto actual. |
| `--kept-list` | Muestra los proyectos registrados. |
| `--log` | Muestra por terminal el historial completo de fclean. |
| `--migrate-cache` | Traslada `~/.cache` a `sgoinfre` y deja un enlace simbólico. |
| `--migrate` | Traslada las extensiones de VS Code a `sgoinfre` y deja un enlace simbólico. |
| `--alias` | Añade el alias de Zsh apuntando a `~/.config/fclean/fclean`. |
| `--install` | Copia el script en `~/.config/fclean/fclean` e instala el alias, el inicio automático y la configuración de Zsh para `sgoinfre`. |
| `--uninstall` | Desactiva el inicio automático y retira la configuración de `sgoinfre` de Zsh. Conserva el script, el alias, el registro de proyectos y el seguimiento de los venvs. |
| `--funinstall` | Retira el script instalado, el alias, el inicio automático, el registro, las copias de `.zshrc` de fclean y el seguimiento de los venvs. Conserva los venvs y los enlaces migrados a `sgoinfre`. |
| Sin opción, `-h` o `--help` | Muestra la ayuda. |

### Cachés y papelera

- Limpia `~/.cache` y la caché personal de `sgoinfre` si el montaje está disponible. Incluye las entradas ocultas y procesa una sola vez una caché enlazada.
- Limpia cachés de npm, Bun, navegadores, editores y otras aplicaciones, incluidas las instalaciones Flatpak y Snap, aunque estén abiertas.
- Retira las versiones de extensiones marcadas en `.obsolete` que ya no figuran en los perfiles comprobados de VS Code.
- Omite archivos de otros propietarios, temporales `.nfs*`, montajes anidados y destinos de enlaces desconocidos.
- Si falta el destino de un enlace conocido de caché o de extensiones, puede recrear el directorio vacío en `sgoinfre`.

### Entornos Python

Cuando `--clean` encuentra por primera vez un entorno virtual de Python asociado a un proyecto, empieza a registrar su uso. Solo lo borra tras cinco días completos sin actividad detectable en el entorno ni en el proyecto.

Para conservar un venv, usa `fclean --keep` desde cualquier subcarpeta de un repositorio Git o proyecto Python. También puedes indicar una ruta, aunque todavía no hayas creado el venv.

```zsh
fclean --keep ~/42/mi-proyecto
fclean --kept-list
fclean --unkeep ~/42/mi-proyecto
```

Con `--fclean`, cada venv protegido pregunta si lo quieres borrar o no. Aunque borres el venv el proyecto sigue registrado.

`--uninstall` conserva el registro y `--funinstall` lo elimina.

> [!WARNING]
> La protección se guarda por ruta en `protected-projects.json`, junto al script instalado. Si mueves o renombras el proyecto, registra su nueva ruta con `--keep` y retira la anterior con `--unkeep`.

### Migrar a sgoinfre

Si los problemas de espacio en `$HOME` son críticos, puedes migrar la caché y las extensiones.

> [!NOTE]
> Este proceso solo está recomendado como último recurso, ya que `sgoinfre` es un espacio común en el campus y no es permanente; haz un uso responsable del mismo.


```bash
fclean --migrate-cache
fclean --migrate
```


## Historial de ejecuciones

Este comando muestra el historial completo, de la entrada más antigua a la más reciente.

```bash
fclean --log
```

Cada línea indica la fecha y hora, la flag, el tipo de ejecución (`automático` o `manual`), el resultado y el código de salida.
