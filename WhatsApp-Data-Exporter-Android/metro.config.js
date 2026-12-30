const {getDefaultConfig, mergeConfig} = require('@react-native/metro-config');
const config = {
  resolver: {
    blockList: [/nodejs-assets[\\/]nodejs-project[\\/].*/]
  }
};
module.exports = mergeConfig(getDefaultConfig(__dirname), config);
