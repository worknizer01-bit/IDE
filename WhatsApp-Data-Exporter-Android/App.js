import React, {useEffect, useState} from 'react';
import {SafeAreaView, StatusBar, StyleSheet, Text, View} from 'react-native';
import WebView from 'react-native-webview';
import nodejs from 'nodejs-mobile-react-native';

export default function App() {
  const [runtimeReady, setRuntimeReady] = useState(false);
  const [runtimeError, setRuntimeError] = useState('');

  useEffect(() => {
    const onMessage = message => {
      if (message === 'SERVER_READY') setRuntimeReady(true);
      if (typeof message === 'string' && message.startsWith('SERVER_ERROR:')) {
        setRuntimeError(message.slice('SERVER_ERROR:'.length));
      }
    };
    nodejs.channel.addListener('message', onMessage);
    try {
      nodejs.start('main.js');
    } catch (error) {
      setRuntimeError(String(error));
    }
    return () => nodejs.channel.removeListener('message', onMessage);
  }, []);

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar barStyle="dark-content" backgroundColor="#f2f6f5" />
      {!runtimeReady ? (
        <View style={styles.loading}>
          <Text style={styles.title}>WhatsApp Data Exporter</Text>
          <Text style={styles.message}>
            {runtimeError || 'Starting the private on-device engine…'}
          </Text>
        </View>
      ) : (
        <WebView
          source={{uri: 'http://127.0.0.1:3210'}}
          javaScriptEnabled
          domStorageEnabled
          originWhitelist={['http://*', 'https://*']}
          mixedContentMode="never"
          style={styles.webview}
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: {flex: 1, backgroundColor: '#f2f6f5'},
  webview: {flex: 1, backgroundColor: '#f2f6f5'},
  loading: {flex: 1, alignItems: 'center', justifyContent: 'center', padding: 28},
  title: {fontSize: 22, fontWeight: '700', color: '#193039', marginBottom: 12},
  message: {fontSize: 15, color: '#52666b', textAlign: 'center'},
});
