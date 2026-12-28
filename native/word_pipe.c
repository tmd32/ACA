/* MIT, ACA contributors. This worker never calls Python. A single mutex
   publishes an immutable prefix of a private token buffer. The producer
   always wins the right to finish or abort, even if the consumer rejects
   its input immediately. Neither reader nor writer waits under the GIL. */
#include "word_pipe.h"
#ifdef ACA_WORD_PIPE
#include <stdlib.h>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <process.h>
#else
#include <pthread.h>
#endif

struct WordPipe {
#ifdef _WIN32
    HANDLE worker;
    SRWLOCK guard;
    CONDITION_VARIABLE event;
#else
    pthread_t worker;
    pthread_mutex_t guard;
    pthread_cond_t event;
#endif
    size_t ready;
    int closed,ok;
    WordConsumer read;
    void *context;
};

#ifdef _WIN32
static void enter(WordPipe *p) { AcquireSRWLockExclusive(&p->guard); }
static void leave(WordPipe *p) { ReleaseSRWLockExclusive(&p->guard); }
static void wake(WordPipe *p) { WakeConditionVariable(&p->event); }
static int pause_until_signal(WordPipe *p) {
    return SleepConditionVariableSRW(&p->event,&p->guard,INFINITE,0)!=0;
}
static unsigned __stdcall consume(void *state) {
    WordPipe *p=(WordPipe*)state;
    p->ok=p->read(p,p->context);
    return 0;
}
#else
static void enter(WordPipe *p) { pthread_mutex_lock(&p->guard); }
static void leave(WordPipe *p) { pthread_mutex_unlock(&p->guard); }
static void wake(WordPipe *p) { pthread_cond_signal(&p->event); }
static int pause_until_signal(WordPipe *p) {
    return pthread_cond_wait(&p->event,&p->guard)==0;
}
static void *consume(void *state) {
    WordPipe *p=(WordPipe*)state;
    p->ok=p->read(p,p->context);
    return NULL;
}
#endif

WordPipe *aca_pipe_start(WordConsumer read,void *context) {
    WordPipe *p=(WordPipe*)calloc(1,sizeof(*p));
    if (!p) return NULL;
    p->read=read;
    p->context=context;
#ifdef _WIN32
    InitializeSRWLock(&p->guard);
    InitializeConditionVariable(&p->event);
    p->worker=(HANDLE)_beginthreadex(NULL,0,consume,p,0,NULL);
    if (!p->worker) {free(p);return NULL;}
#else
    if (pthread_mutex_init(&p->guard,NULL)!=0) {free(p);return NULL;}
    if (pthread_cond_init(&p->event,NULL)!=0) {
        pthread_mutex_destroy(&p->guard);
        free(p);return NULL;
    }
    if (pthread_create(&p->worker,NULL,consume,p)!=0) {
        pthread_cond_destroy(&p->event);
        pthread_mutex_destroy(&p->guard);
        free(p);return NULL;
    }
#endif
    return p;
}

/* Only the consumer calls wait. A failed producer closes with zero bytes.
   A new prefix is never considered readable before the producer finishes
   all stores to that prefix, including any bounded speculative tail stores. */
size_t aca_pipe_wait(WordPipe *p,size_t need) {
    enter(p);
    while (p->ready<need && !p->closed) {
        if (!pause_until_signal(p)) {leave(p);return 0;}
    }
    size_t result=p->ready;
    leave(p);
    return result;
}

void aca_pipe_send(WordPipe *p,size_t available) {
    enter(p);
    p->ready=available;
    wake(p);
    leave(p);
}

int aca_pipe_finish(WordPipe *p,size_t total,int success) {
    enter(p);
    p->ready=success ? total : 0;
    p->closed=1;
    wake(p);
    leave(p);
#ifdef _WIN32
    WaitForSingleObject(p->worker,INFINITE);
    CloseHandle(p->worker);
#else
    pthread_join(p->worker,NULL);
    pthread_cond_destroy(&p->event);
    pthread_mutex_destroy(&p->guard);
#endif
    int ok=p->ok;
    free(p);
    return success && ok;
}
#endif
