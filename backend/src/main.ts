import 'dotenv/config';
import 'reflect-metadata';
import { ValidationPipe } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import { DocumentBuilder, SwaggerModule } from '@nestjs/swagger';
import { AppModule } from './app.module';

export function configureApp(app: any) {
  app.setGlobalPrefix('api', { exclude: [] });
  app.enableCors({ origin: (process.env.WEB_ORIGIN ?? 'http://localhost:3000').split(','), credentials: true });
  app.useGlobalPipes(new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true }));
  // 기본 보안 헤더 (API 응답은 화면에 끼워 넣거나 형식을 추측해 읽지 못하게)
  app.use((_req: unknown, res: { setHeader: (k: string, v: string) => void }, next: () => void) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('X-Frame-Options', 'DENY');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('Cross-Origin-Resource-Policy', 'same-site');
    if (process.env.NODE_ENV === 'production') res.setHeader('Strict-Transport-Security', 'max-age=15552000; includeSubDomains');
    next();
  });
  return app;
}

async function bootstrap() {
  for (const k of ['DATABASE_URL', 'JWT_SECRET', 'RECORDING_KEY']) {
    if (!process.env[k]) throw new Error(`${k} 환경변수가 필요해요`);
  }
  const app = configureApp(await NestFactory.create(AppModule));
  // API 문서는 운영에서 기본으로 닫는다 (ENABLE_API_DOCS=1 로 열 수 있음)
  if (process.env.NODE_ENV === 'production' && process.env.ENABLE_API_DOCS !== '1') {
    await app.listen(Number(process.env.PORT ?? 4000));
    return;
  }
  const doc = SwaggerModule.createDocument(
    app,
    new DocumentBuilder().setTitle('말랑말랑 API').setDescription('발음 연습 서비스 REST API').setVersion('0.1.0').addBearerAuth().build(),
  );
  SwaggerModule.setup('api/docs', app, doc);
  await app.listen(Number(process.env.PORT ?? 4000));
}

if (require.main === module) void bootstrap();
