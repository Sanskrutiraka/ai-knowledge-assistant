import React from 'react';
import { StyleSheet, View, Text, ActivityIndicator, TouchableOpacity } from 'react-native';
import { useRouter } from 'expo-router';

interface StateViewProps {
  loading?: boolean;
  loadingMessage?: string;
  error?: string | null;
  onRetry?: () => void;
  empty?: boolean;
  emptyMessage?: string;
  emptySubtext?: string;
  children?: React.ReactNode;
}

export function StateView({
  loading,
  loadingMessage = 'Loading...',
  error,
  onRetry,
  empty,
  emptyMessage = 'No items found',
  emptySubtext,
  children,
}: StateViewProps) {
  const router = useRouter();

  if (loading) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#2563eb" />
        <Text style={styles.loadingText}>{loadingMessage}</Text>
      </View>
    );
  }

  if (error) {
    const isSettingsError =
      error.toLowerCase().includes('settings') ||
      error.toLowerCase().includes('no api base url') ||
      error.toLowerCase().includes('gear icon');

    return (
      <View style={styles.centerContainer}>
        <View style={[styles.errorIconCircle, isSettingsError && styles.settingsIconCircle]}>
          <Text style={[styles.errorIconText, isSettingsError && styles.settingsIconText]}>
            {isSettingsError ? '⚙️' : '!'}
          </Text>
        </View>
        <Text style={styles.errorTitle}>
          {isSettingsError ? 'Configuration Required' : 'Something went wrong'}
        </Text>
        <Text style={styles.errorMessage}>{error}</Text>
        {isSettingsError ? (
          <TouchableOpacity
            style={styles.settingsButton}
            onPress={() => router.push('/modal')}
            activeOpacity={0.8}
          >
            <Text style={styles.buttonText}>Open Settings</Text>
          </TouchableOpacity>
        ) : (
          onRetry && (
            <TouchableOpacity style={styles.retryButton} onPress={onRetry} activeOpacity={0.8}>
              <Text style={styles.buttonText}>Retry</Text>
            </TouchableOpacity>
          )
        )}
      </View>
    );
  }

  if (empty) {
    return (
      <View style={styles.centerContainer}>
        <Text style={styles.emptyTitle}>{emptyMessage}</Text>
        {emptySubtext && <Text style={styles.emptySubtitle}>{emptySubtext}</Text>}
      </View>
    );
  }

  return <>{children}</>;
}

const styles = StyleSheet.create({
  centerContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  loadingText: {
    marginTop: 12,
    fontSize: 14,
    color: '#64748b',
  },
  errorIconCircle: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: '#fee2e2',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 12,
  },
  settingsIconCircle: {
    backgroundColor: '#eff6ff',
  },
  errorIconText: {
    fontSize: 22,
    fontWeight: 'bold',
    color: '#dc2626',
  },
  settingsIconText: {
    fontSize: 20,
  },
  errorTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: '#1e293b',
    marginBottom: 6,
    textAlign: 'center',
  },
  errorMessage: {
    fontSize: 14,
    color: '#64748b',
    textAlign: 'center',
    marginBottom: 16,
    lineHeight: 20,
  },
  retryButton: {
    backgroundColor: '#2563eb',
    paddingVertical: 10,
    paddingHorizontal: 22,
    borderRadius: 8,
  },
  settingsButton: {
    backgroundColor: '#2563eb',
    paddingVertical: 10,
    paddingHorizontal: 22,
    borderRadius: 8,
  },
  buttonText: {
    color: '#ffffff',
    fontSize: 14,
    fontWeight: '600',
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#475569',
    textAlign: 'center',
    marginBottom: 6,
  },
  emptySubtitle: {
    fontSize: 13,
    color: '#94a3b8',
    textAlign: 'center',
    lineHeight: 18,
  },
});
