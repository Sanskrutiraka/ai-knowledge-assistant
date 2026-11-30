import Constants from 'expo-constants';
import AsyncStorage from '@react-native-async-storage/async-storage';

export interface AppConfig {
  apiBaseUrl: string;
  apiKey: string;
}

const STORAGE_KEY_BASE_URL = '@ai_assistant_api_base_url';
const STORAGE_KEY_API_KEY = '@ai_assistant_api_key';

// Read initial values from Expo public env or app.config
const initialEnvBaseUrl =
  process.env.EXPO_PUBLIC_API_BASE_URL ||
  Constants.expoConfig?.extra?.apiBaseUrl ||
  '';

const initialEnvApiKey =
  process.env.EXPO_PUBLIC_API_KEY ||
  Constants.expoConfig?.extra?.apiKey ||
  '';

let cachedConfig: AppConfig = {
  apiBaseUrl: initialEnvBaseUrl.trim().replace(/\/+$/, ''),
  apiKey: initialEnvApiKey.trim(),
};

let hasInitializedFromStorage = false;

/**
 * Initializes and retrieves active configuration, checking AsyncStorage first,
 * falling back to EXPO_PUBLIC_* env values.
 */
export async function getAppConfigAsync(): Promise<AppConfig> {
  try {
    const [storedUrl, storedKey] = await Promise.all([
      AsyncStorage.getItem(STORAGE_KEY_BASE_URL),
      AsyncStorage.getItem(STORAGE_KEY_API_KEY),
    ]);

    const apiBaseUrl = (storedUrl !== null ? storedUrl : cachedConfig.apiBaseUrl).trim().replace(/\/+$/, '');
    const apiKey = (storedKey !== null ? storedKey : cachedConfig.apiKey).trim();

    cachedConfig = { apiBaseUrl, apiKey };
    hasInitializedFromStorage = true;
    return cachedConfig;
  } catch {
    return cachedConfig;
  }
}

/**
 * Synchronous getter returning the latest cached configuration.
 */
export function getAppConfig(): AppConfig {
  // Trigger background sync if not yet initialized
  if (!hasInitializedFromStorage) {
    getAppConfigAsync().catch(() => {});
  }
  return cachedConfig;
}

/**
 * Persistently saves API Base URL and API Key to AsyncStorage.
 */
export async function saveAppConfig(newConfig: Partial<AppConfig>): Promise<AppConfig> {
  const updatedUrl =
    newConfig.apiBaseUrl !== undefined
      ? newConfig.apiBaseUrl.trim().replace(/\/+$/, '')
      : cachedConfig.apiBaseUrl;

  const updatedKey =
    newConfig.apiKey !== undefined
      ? newConfig.apiKey.trim()
      : cachedConfig.apiKey;

  await Promise.all([
    AsyncStorage.setItem(STORAGE_KEY_BASE_URL, updatedUrl),
    AsyncStorage.setItem(STORAGE_KEY_API_KEY, updatedKey),
  ]);

  cachedConfig = {
    apiBaseUrl: updatedUrl,
    apiKey: updatedKey,
  };
  hasInitializedFromStorage = true;

  return cachedConfig;
}
