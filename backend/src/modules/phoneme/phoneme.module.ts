import {
  BadGatewayException,
  BadRequestException,
  Body,
  Controller,
  Get,
  HttpException,
  Injectable,
  Module,
  Post,
  UploadedFile,
  UseInterceptors,
} from '@nestjs/common';
import { FileInterceptor } from '@nestjs/platform-express';
import { ApiBearerAuth, ApiConsumes, ApiTags } from '@nestjs/swagger';
import { Throttle } from '@nestjs/throttler';
import { Type } from 'class-transformer';
import { ArrayMaxSize, IsArray, IsIn, IsInt, IsOptional, IsString, Max, MaxLength, Min, MinLength } from 'class-validator';

/**
 * 음소 엔진(analyzer/phonetic_api, 내부 서비스) 프록시.
 * - recognize: 목표 단어를 받지 않는다 (DTO 에 없음 → forbidNonWhitelisted 로 400)
 * - 녹음은 저장하지 않는다 (실험실 화면용). 학습 기록 저장은 기존 /attempts 흐름을 쓴다.
 */
const MAX_AUDIO_BYTES = 10 * 1024 * 1024;
/** 모델 추론은 무거워서 다른 API(분당 300회)보다 훨씬 적게 허용한다 */
const HEAVY = { default: { ttl: 60_000, limit: 20 } };
const AUDIO_TYPES = /^(audio\/|video\/webm|video\/mp4|application\/octet-stream)/;
const audioOnly = (_req: unknown, file: { mimetype: string }, cb: (e: Error | null, ok: boolean) => void) =>
  AUDIO_TYPES.test(file.mimetype) ? cb(null, true) : cb(new BadRequestException({ code: 'NOT_AUDIO', message: '녹음 파일만 올릴 수 있어요' }), false);

class RecognizeDto {
  @IsOptional() @IsString() @MaxLength(200) models?: string;
  @IsOptional() @IsIn(['default', 'korean', 'full_ipa']) inventoryMode?: string;
  @IsOptional() @Type(() => Number) @IsInt() @Min(1) @Max(10) topK?: number;
}

class AnalyzeDto extends RecognizeDto {
  @IsString() @MinLength(1) @MaxLength(40) targetText!: string;
}

class CompareDto {
  @IsArray() @ArrayMaxSize(400) phones!: Record<string, unknown>[];
  @IsString() @MinLength(1) @MaxLength(40) targetText!: string;
  @IsOptional() @IsString() @MaxLength(80) targetPronunciation?: string;
}

class CompareRecognitionDto {
  @IsString() @MinLength(1) @MaxLength(40) recognitionId!: string;
  @IsString() @MinLength(1) @MaxLength(40) targetText!: string;
}

@Injectable()
export class PhonemeService {
  private base = (process.env.PHONETIC_URL ?? 'http://localhost:8001').replace(/\/$/, '');

  async call(path: string, init: RequestInit & { timeoutMs?: number } = {}) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), init.timeoutMs ?? 60_000);
    try {
      const r = await fetch(this.base + path, { ...init, signal: ctl.signal });
      const body = await r.json().catch(() => ({}));
      if (!r.ok) throw new HttpException(body?.detail ?? body, r.status);
      return body;
    } catch (e) {
      if (e instanceof HttpException) throw e;
      throw new BadGatewayException({ code: 'PHONETIC_UNAVAILABLE', message: '음소 엔진에 연결할 수 없습니다' });
    } finally {
      clearTimeout(t);
    }
  }

  form(file: Express.Multer.File, fields: Record<string, string | number | undefined>) {
    if (!file?.buffer?.length) throw new BadRequestException({ code: 'EMPTY_AUDIO' });
    const fd = new FormData();
    fd.append('audio', new Blob([new Uint8Array(file.buffer)], { type: file.mimetype || 'application/octet-stream' }), file.originalname || 'audio.wav');
    for (const [k, v] of Object.entries(fields)) if (v !== undefined && v !== '') fd.append(k, String(v));
    return fd;
  }
}

@ApiTags('phoneme')
@ApiBearerAuth()
@Controller()
export class PhonemeController {
  constructor(private s: PhonemeService) {}

  /** 목표 단어 없이 음성만으로 음소 인식 */
  @Throttle(HEAVY)
  @Post('phoneme/recognize')
  @ApiConsumes('multipart/form-data')
  @UseInterceptors(FileInterceptor('audio', { limits: { fileSize: MAX_AUDIO_BYTES, files: 1 }, fileFilter: audioOnly }))
  recognize(@Body() dto: RecognizeDto, @UploadedFile() file: Express.Multer.File) {
    return this.s.call('/api/phoneme/recognize', { method: 'POST', body: this.s.form(file, { ...dto }) });
  }

  /** 이미 나온 음소 ↔ 목표 비교 */
  @Post('phoneme/compare')
  compare(@Body() dto: CompareDto) {
    return this.s.call('/api/phoneme/compare', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(dto) });
  }

  /** 같은 녹음을 다시 인식하지 않고 목표만 붙여 비교 (엔진이 최근 인식 결과만 기억) */
  @Post('phoneme/compare-recognition')
  compareRecognition(@Body() dto: CompareRecognitionDto) {
    return this.s.call('/api/phoneme/compare-recognition', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(dto) });
  }

  /** 인식(목표 없음) → 비교 → 분석을 한 번에. 응답에 단계별 결과가 따로 들어 있다 */
  @Throttle(HEAVY)
  @Post('pronunciation/analyze')
  @ApiConsumes('multipart/form-data')
  @UseInterceptors(FileInterceptor('audio', { limits: { fileSize: MAX_AUDIO_BYTES, files: 1 }, fileFilter: audioOnly }))
  analyze(@Body() dto: AnalyzeDto, @UploadedFile() file: Express.Multer.File) {
    const { targetText, ...rest } = dto;
    return this.s.call('/api/pronunciation/analyze', { method: 'POST', body: this.s.form(file, { ...rest, targetText }), timeoutMs: 120_000 });
  }

  @Get('phoneme/models')
  models() {
    return this.s.call('/api/models', { timeoutMs: 120_000 });
  }

  @Get('phoneme/health')
  health() {
    return this.s.call('/api/health', { timeoutMs: 120_000 });
  }
}

@Module({ controllers: [PhonemeController], providers: [PhonemeService] })
export class PhonemeModule {}
