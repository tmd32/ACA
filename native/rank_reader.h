/* MIT, ACA contributors. The rank decoder can read an entire immutable
   input or successive prefixes produced on another worker. A sorted
   alphabet is reconstructed by the consumer in its own leading space. */
#ifndef ACA_RANK_READER
#define ACA_RANK_READER
#include <stdint.h>
#include "word_pipe.h"

typedef struct {
    const uint8_t *src;
    size_t amount,local;
    WordPipe *pipe;
} RankInput;

/* 'need' is an exclusive offset in the logical stream. Only the bytes
   after local come from the producer. Zero published bytes on abort can
   never satisfy a request for another rank. */
static inline const uint8_t *aca_rank_end(const RankInput *r,size_t need) {
    if (need>r->amount || r->local>r->amount) return NULL;
    if (!r->pipe) return r->src+r->amount;
    if (need<=r->local) return r->src+r->local;
    size_t ready=aca_pipe_wait(r->pipe,need-r->local);
    if (ready<need-r->local || ready>r->amount-r->local) return NULL;
    return r->src+r->local+ready;
}

int aca_restore_utf8(uint8_t *,size_t,RankInput,int);
int aca_restore_units16(uint8_t *,size_t,RankInput,int);
int aca_restore_alphabet(uint8_t *,size_t,size_t,const uint8_t *,size_t,
                         uint8_t *,WordPipe *);
#endif
