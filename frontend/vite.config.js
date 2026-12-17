import {defineConfig,loadEnv} from 'vite';
export default defineConfig(({mode})=>{const e=loadEnv(mode,process.cwd(),'');return {server:{port:5173,strictPort:true,proxy:{'/api':{target:e.VITE_BACKEND_PROXY_TARGET||'http://localhost:5000',changeOrigin:true}}}}});
