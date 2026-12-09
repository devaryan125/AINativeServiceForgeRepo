function PipelineReporter(baseReporterDecorator) {
  baseReporterDecorator(this);
  this.onSpecComplete = (_browser, result) => {
    this.write('\nPIPELINE_CASE %s\n', JSON.stringify({
      id: [...result.suite, result.description].join(' / '),
      status: result.skipped ? 'skipped' : result.success ? 'passed' : 'failed'
    }));
  };
}
PipelineReporter.$inject = ['baseReporterDecorator'];

module.exports = config => config.set({
  frameworks: ['jasmine', '@angular-devkit/build-angular'],
  plugins: [
    require('karma-jasmine'),
    require('karma-chrome-launcher'),
    require('@angular-devkit/build-angular/plugins/karma'),
    { 'reporter:pipeline': ['type', PipelineReporter] }
  ],
  reporters: ['progress', 'pipeline'],
  browsers: ['ChromeHeadless'],
  singleRun: true
});
