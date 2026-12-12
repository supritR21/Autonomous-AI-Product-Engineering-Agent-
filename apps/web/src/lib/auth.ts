import { betterAuth } from 'better-auth';
import { jwt } from 'better-auth/plugins';
import { Pool } from 'pg';

export const auth = betterAuth({
  database: new Pool({connectionString: process.env.AUTH_DATABASE_URL}),
  emailAndPassword: {enabled: true},
  plugins: [jwt({jwt: {issuer: process.env.JWT_ISSUER, audience: process.env.JWT_AUDIENCE}})],
});
