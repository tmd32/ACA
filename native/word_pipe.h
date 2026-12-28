/* MIT, ACA contributors. One producer and one consumer per eligible group. */
#ifndef ACA_WORD_PIPE_H
#define ACA_WORD_PIPE_H
#include <stddef.h>

typedef struct WordPipe WordPipe;
#if defined(ACA_FRAME_CODECS) && !defined(ACA_NO_PIPELINE) && \
        (defined(_WIN32) || defined(__unix__) || defined(__APPLE__))
#define ACA_WORD_PIPE
typedef int (*WordConsumer)(WordPipe *,void *);
WordPipe *aca_pipe_start(WordConsumer,void *);
size_t aca_pipe_wait(WordPipe *,size_t);
void aca_pipe_send(WordPipe *,size_t);
int aca_pipe_finish(WordPipe *,size_t,int);
#else
static inline size_t aca_pipe_wait(WordPipe *pipe,size_t need) { return 0; }
static inline void aca_pipe_send(WordPipe *pipe,size_t n) {}
#endif
#endif
