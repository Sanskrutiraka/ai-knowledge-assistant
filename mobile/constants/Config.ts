import Constants from 'expo-constants';

export interface AppConfig {
  apiBaseUrl: string;
  apiKey: string;
}

export function getAppConfig(): AppConfig {
  const extra = Constants.expoConfig?.extra;

  // Priority: 1. expoConfig.extra (via app.config.ts), 2. EXPO_PUBLIC_* env vars, 3. sensible local fallback
  const rawBaseUrl =
    extra?.apiBaseUrl ||
    process.env.EXPO_PUBLIC_API_BASE_URL ||
    'http://10.0.2.2:10000';

  const rawApiKey =
    extra?.apiKey ||
    process.env.EXPO_PUBLIC_API_KEY ||
    '';

  // Strip trailing slashes from base URL
  const apiBaseUrl = rawBaseUrl.replace(/\/+$/, '');
  const apiKey = rawApiKey.trim();

  return {
    apiBaseUrl,
    apiKey,
  };
}
