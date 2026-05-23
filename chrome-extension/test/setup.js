global.chrome = {
    runtime: {
        sendMessage: jest.fn(),
        lastError: null,
        onMessage: { addListener: jest.fn() },
    },
    storage: {
        local: {
            get: jest.fn((keys, cb) => cb({ jwt: "test-jwt" })),
            set: jest.fn((data, cb) => cb && cb()),
        },
    },
};
global.fetch = jest.fn();
