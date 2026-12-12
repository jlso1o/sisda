# SISDA · Sistema Integral de Seguimiento y Desarrollo Académico

Versión inicial. Utiliza las ocho tablas creadas previamente en Supabase y sus políticas RLS. No contiene credenciales ni actividades ficticias.

## Publicación
1. Descomprimir y cargar los archivos en la raíz de un repositorio GitHub privado llamado sisda. La ruta principal debe ser app.py, no sisda/app.py. Incluir los archivos ocultos .streamlit/config.toml y .gitignore (opcional para el despliegue, recomendado para el repositorio).
2. En https://share.streamlit.io/ crear una aplicación desde el repositorio, seleccionar la rama main y app.py.
3. En Advanced settings > Secrets (o Settings > Secrets de la aplicación) añadir:

```toml
[supabase]
url = "https://TU-PROYECTO.supabase.co"
key = "sb_publishable_TU_CLAVE"
```

Usar la publishable key, nunca service_role ni secret key. No subir secrets.toml a GitHub.
4. Publicar; mantener la aplicación privada si la configuración lo permite. En Supabase Authentication desactivar el registro público de nuevos usuarios si el sistema será de acceso restringido; el usuario previamente creado seguirá pudiendo entrar. Iniciar sesión con el correo y contraseña creados en Authentication > Users.
5. Completar Configuración, registrar una actividad real, verificar que aparece en Supabase, generar un informe y descargar Word/PDF.

## Local (opcional)
`python -m venv .venv`, activar el entorno, `pip install -r requirements.txt`, crear `.streamlit/secrets.toml` con el contenido anterior y ejecutar `streamlit run app.py`.

## Alcance
Inicio con indicadores, registro y edición de actividades y proyectos, catálogo de vinculación, registro de evidencias por enlace, perfil, informes ejecutivo y detallado con histórico y descargas Word/PDF. Los periodos son seleccionables y permiten informes semanales, mensuales o anuales. Los informes conservan una instantánea de los datos. No se impone adscripción institucional ni se atribuyen colaboraciones no registradas. Las horas y avances son opcionales. Esta versión no incluye borrado desde la interfaz, carga de archivos, administración de catálogos ni informes estadísticos independientes. El acceso real a Supabase y el despliegue deben probarse con la cuenta del propietario.
