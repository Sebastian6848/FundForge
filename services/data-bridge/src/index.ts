import 'dotenv/config';
import { createApp } from './app.js';
import { logger } from './core/logger.js';

const port = Number(process.env.PORT ?? 3100);

const app = createApp();

app.listen(port, process.env.BRIDGE_HOST ?? '127.0.0.1', () => {
  logger.info('FundForge data bridge started', {
    port,
    env: process.env.NODE_ENV ?? 'development',
  });
});
