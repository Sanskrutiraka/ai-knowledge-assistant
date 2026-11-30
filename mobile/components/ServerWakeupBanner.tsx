import React from 'react';
import { StyleSheet, View, Text, ActivityIndicator } from 'react-native';
import { WakeupState } from '../types/api';

interface ServerWakeupBannerProps {
  state: WakeupState;
}

export function ServerWakeupBanner({ state }: ServerWakeupBannerProps) {
  if (!state.isWaking) {
    return null;
  }

  return (
    <View style={styles.banner}>
      <ActivityIndicator size="small" color="#92400e" style={styles.spinner} />
      <View style={styles.textContainer}>
        <Text style={styles.title}>Server Waking Up</Text>
        <Text style={styles.subtitle}>{state.message}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    backgroundColor: '#fef3c7',
    borderBottomWidth: 1,
    borderBottomColor: '#fde68a',
    paddingHorizontal: 16,
    paddingVertical: 10,
    flexDirection: 'row',
    alignItems: 'center',
  },
  spinner: {
    marginRight: 10,
  },
  textContainer: {
    flex: 1,
  },
  title: {
    fontSize: 13,
    fontWeight: '700',
    color: '#92400e',
  },
  subtitle: {
    fontSize: 12,
    color: '#b45309',
    marginTop: 2,
  },
});
