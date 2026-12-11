export interface IGreetingServiceConfig {
  greeting: string;
}

export class GreetingServiceManager {
  private config: IGreetingServiceConfig;

  constructor(config: IGreetingServiceConfig) {
    this.config = config;
  }

  public generateGreeting(name: string): string {
    const greetingMessage: string = `${this.config.greeting}, ${name}!`;
    return greetingMessage;
  }
}
