FROM node:22-alpine AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN node scripts/build-web.mjs

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
RUN addgroup -g 10001 -S arena && adduser -u 10001 -S arena -G arena
COPY --from=builder --chown=10001:10001 /app/package.json ./package.json
COPY --from=builder --chown=10001:10001 /app/dist ./dist
COPY --from=builder --chown=10001:10001 /app/locales ./locales
USER 10001:10001
EXPOSE 3000
HEALTHCHECK --interval=10s --timeout=2s --start-period=5s --retries=3 CMD node -e "const fs=require('node:fs');if(!fs.existsSync('/app/dist/index.html'))process.exit(1);"
CMD ["node", "-e", "const http=require('node:http'),fs=require('node:fs'),path=require('node:path');const dist=path.join(process.cwd(),'dist');const mime={'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.json':'application/json; charset=utf-8'};http.createServer((req,res)=>{if(req.url==='/api/v1/healthz'){res.writeHead(200,{'Content-Type':'application/json'});return res.end(JSON.stringify({status:'ok',service:'web-arena-ui'}));}if(req.url==='/api/v1/readyz'){res.writeHead(200,{'Content-Type':'application/json'});return res.end(JSON.stringify({status:'ready',region:process.env.APP_REGION||'global',degraded:false}));}const rel=req.url==='/'?'index.html':req.url.replace(/^\\/+/, '');const target=path.resolve(dist,rel);if(!target.startsWith(dist)||!fs.existsSync(target)){res.writeHead(404);return res.end('Not Found');}const ext=path.extname(target);res.writeHead(200,{'Content-Type':mime[ext]||'application/octet-stream'});fs.createReadStream(target).pipe(res);}).listen(Number(process.env.PORT||3000),'0.0.0.0');"]
