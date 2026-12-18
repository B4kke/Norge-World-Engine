import {defineConfig} from 'vite';
export default defineConfig({build:{rollupOptions:{input:{index:'index.html',compare:'compare.html'}}},publicDir:false});
