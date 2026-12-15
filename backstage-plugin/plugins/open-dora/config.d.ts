export interface Config {
  'open-dora': {
    /**
     * OpenDORA API root URL
     * @visibility frontend
     */
    apiBaseUrl: string;
    /** @visibility frontend */
    semanticReportsUrl?: string;
    /** @visibility frontend */
    semanticProject?: string;
  };
}
