import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
  base: '/static/vue/',
  plugins: [vue()],
  build: {
    outDir: '../app/static/vue',
    emptyOutDir: true,
    rollupOptions: {
      input: { OrganizacionCreador: 'src/OrganizacionCreador.css', cartera: 'src/cartera.js', plantillas_admin: 'src/plantillas_admin.js', correos_admin: 'src/correos_admin.js', notificaciones_ssoma: 'src/notificaciones_ssoma.js', requerimientos: 'src/requerimientos.js', shell: 'src/shell.js', configuracion: 'src/configuracion.js', notificaciones: 'src/notificaciones.js', expedientes: 'src/expedientes.js', expediente_resumen: 'src/expediente_resumen.js', mis_expedientes: 'src/mis_expedientes.js', aprobaciones: 'src/aprobaciones.js', directorio_proveedores: 'src/directorio_proveedores.js', proveedor_editor: 'src/proveedor_editor.js', mi_sello: 'src/mi_sello.js', dashboard: 'src/dashboard.js', asignaciones: 'src/asignaciones.js', auditoria: 'src/auditoria.js', login: 'src/login.js', tdr_page: 'src/tdr_page.js', documento_editor: 'src/documento_editor.js', documento_detalle: 'src/documento_detalle.js', firmas_intro: 'src/firmas_intro.js', revision_aprobador: 'src/revision_aprobador.js' },
      output: { entryFileNames: '[name].js', assetFileNames: '[name][extname]', chunkFileNames: 'shared-[hash].js' }
    }
  }
});
