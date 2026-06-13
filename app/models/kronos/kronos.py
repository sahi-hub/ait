import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from huggingface_hub import PyTorchModelHubMixin
from tqdm import trange

from .module import (
    RMSNorm, TransformerBlock, HierarchicalEmbedding, DependencyAwareLayer,
    DualHead, TemporalEmbedding, BSQuantizer,
)


class KronosTokenizer(nn.Module, PyTorchModelHubMixin):
    def __init__(self, d_in, d_model, n_heads, ff_dim, n_enc_layers, n_dec_layers,
                 ffn_dropout_p, attn_dropout_p, resid_dropout_p,
                 s1_bits, s2_bits, beta, gamma0, gamma, zeta, group_size):
        super().__init__()
        self.d_in = d_in
        self.d_model = d_model
        self.n_heads = n_heads
        self.ff_dim = ff_dim
        self.enc_layers = n_enc_layers
        self.dec_layers = n_dec_layers
        self.ffn_dropout_p = ffn_dropout_p
        self.attn_dropout_p = attn_dropout_p
        self.resid_dropout_p = resid_dropout_p
        self.s1_bits = s1_bits
        self.s2_bits = s2_bits
        self.codebook_dim = s1_bits + s2_bits
        self.embed = nn.Linear(self.d_in, self.d_model)
        self.head = nn.Linear(self.d_model, self.d_in)
        self.encoder = nn.ModuleList([
            TransformerBlock(self.d_model, self.n_heads, self.ff_dim,
                             self.ffn_dropout_p, self.attn_dropout_p, self.resid_dropout_p)
            for _ in range(self.enc_layers - 1)
        ])
        self.decoder = nn.ModuleList([
            TransformerBlock(self.d_model, self.n_heads, self.ff_dim,
                             self.ffn_dropout_p, self.attn_dropout_p, self.resid_dropout_p)
            for _ in range(self.dec_layers - 1)
        ])
        self.quant_embed = nn.Linear(in_features=self.d_model, out_features=self.codebook_dim)
        self.post_quant_embed_pre = nn.Linear(in_features=self.s1_bits, out_features=self.d_model)
        self.post_quant_embed = nn.Linear(in_features=self.codebook_dim, out_features=self.d_model)
        self.tokenizer = BSQuantizer(self.s1_bits, self.s2_bits, beta, gamma0, gamma, zeta, group_size)

    def forward(self, x):
        z = self.embed(x)
        for layer in self.encoder:
            z = layer(z)
        z = self.quant_embed(z)
        bsq_loss, quantized, z_indices = self.tokenizer(z)
        quantized_pre = quantized[:, :, :self.s1_bits]
        z_pre = self.post_quant_embed_pre(quantized_pre)
        z = self.post_quant_embed(quantized)
        for layer in self.decoder:
            z_pre = layer(z_pre)
        z_pre = self.head(z_pre)
        for layer in self.decoder:
            z = layer(z)
        z = self.head(z)
        return (z_pre, z), bsq_loss, quantized, z_indices

    def indices_to_bits(self, x, half=False):
        if half:
            x1 = x[0]
            x2 = x[1]
            mask = 2 ** torch.arange(self.codebook_dim // 2, device=x1.device, dtype=torch.long)
            x1 = (x1.unsqueeze(-1) & mask) != 0
            x2 = (x2.unsqueeze(-1) & mask) != 0
            x = torch.cat([x1, x2], dim=-1)
        else:
            mask = 2 ** torch.arange(self.codebook_dim, device=x.device, dtype=torch.long)
            x = (x.unsqueeze(-1) & mask) != 0
        x = x.float() * 2 - 1
        q_scale = 1. / (self.codebook_dim ** 0.5)
        x = x * q_scale
        return x

    def encode(self, x, half=False):
        z = self.embed(x)
        for layer in self.encoder:
            z = layer(z)
        z = self.quant_embed(z)
        bsq_loss, quantized, z_indices = self.tokenizer(z, half=half, collect_metrics=False)
        return z_indices

    def decode(self, x, half=False):
        quantized = self.indices_to_bits(x, half)
        z = self.post_quant_embed(quantized)
        for layer in self.decoder:
            z = layer(z)
        z = self.head(z)
        return z


def top_k_top_p_filtering(logits, top_k=0, top_p=1.0, filter_value=-float("Inf"), min_tokens_to_keep=1):
    if top_k > 0:
        top_k = min(max(top_k, min_tokens_to_keep), logits.size(-1))
        indices_to_remove = logits < torch.topk(logits, top_k)[0][..., -1, None]
        logits[indices_to_remove] = filter_value
        return logits
    if top_p < 1.0:
        sorted_logits, sorted_indices = torch.sort(logits, descending=True)
        cumulative_probs = torch.cumsum(F.softmax(sorted_logits, dim=-1), dim=-1)
        sorted_indices_to_remove = cumulative_probs > top_p
        if min_tokens_to_keep > 1:
            sorted_indices_to_remove[..., :min_tokens_to_keep] = 0
        sorted_indices_to_remove[..., 1:] = sorted_indices_to_remove[..., :-1].clone()
        sorted_indices_to_remove[..., 0] = 0
        indices_to_remove = sorted_indices_to_remove.scatter(1, sorted_indices, sorted_indices_to_remove)
        logits[indices_to_remove] = filter_value
        return logits


def sample_from_logits(logits, temperature=1.0, top_k=None, top_p=None, sample_logits=True):
    logits = logits / temperature
    if top_k is not None or top_p is not None:
        if top_k > 0 or top_p < 1.0:
            logits = top_k_top_p_filtering(logits, top_k=top_k, top_p=top_p)
    probs = F.softmax(logits, dim=-1)
    if not sample_logits:
        _, x = torch.topk(probs, k=1, dim=-1)
    else:
        x = torch.multinomial(probs, num_samples=1)
    return x


def calc_time_stamps(x_timestamp):
    time_df = pd.DataFrame()
    time_df['minute'] = x_timestamp.dt.minute
    time_df['hour'] = x_timestamp.dt.hour
    time_df['weekday'] = x_timestamp.dt.weekday
    time_df['day'] = x_timestamp.dt.day
    time_df['month'] = x_timestamp.dt.month
    return time_df


class Kronos(nn.Module, PyTorchModelHubMixin):
    def __init__(self, s1_bits, s2_bits, n_layers, d_model, n_heads, ff_dim,
                 ffn_dropout_p, attn_dropout_p, resid_dropout_p,
                 token_dropout_p, learn_te):
        super().__init__()
        self.s1_bits = s1_bits
        self.s2_bits = s2_bits
        self.n_layers = n_layers
        self.d_model = d_model
        self.n_heads = n_heads
        self.learn_te = learn_te
        self.ff_dim = ff_dim
        self.ffn_dropout_p = ffn_dropout_p
        self.attn_dropout_p = attn_dropout_p
        self.resid_dropout_p = resid_dropout_p
        self.token_dropout_p = token_dropout_p
        self.s1_vocab_size = 2 ** self.s1_bits
        self.token_drop = nn.Dropout(self.token_dropout_p)
        self.embedding = HierarchicalEmbedding(self.s1_bits, self.s2_bits, self.d_model)
        self.time_emb = TemporalEmbedding(self.d_model, self.learn_te)
        self.transformer = nn.ModuleList([
            TransformerBlock(self.d_model, self.n_heads, self.ff_dim,
                             self.ffn_dropout_p, self.attn_dropout_p, self.resid_dropout_p)
            for _ in range(self.n_layers)
        ])
        self.norm = RMSNorm(self.d_model)
        self.dep_layer = DependencyAwareLayer(self.d_model)
        self.head = DualHead(self.s1_bits, self.s2_bits, self.d_model)
        self.apply(self._init_weights)

    def _init_weights(self, module):
        if isinstance(module, nn.Linear):
            nn.init.xavier_normal_(module.weight)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0, std=self.embedding.d_model ** -0.5)
        elif isinstance(module, nn.LayerNorm):
            nn.init.ones_(module.weight)
            nn.init.zeros_(module.bias)
        elif isinstance(module, RMSNorm):
            nn.init.ones_(module.weight)

    def forward(self, s1_ids, s2_ids, stamp=None, padding_mask=None,
                use_teacher_forcing=False, s1_targets=None):
        x = self.embedding([s1_ids, s2_ids])
        if stamp is not None:
            time_embedding = self.time_emb(stamp)
            x = x + time_embedding
        x = self.token_drop(x)
        for layer in self.transformer:
            x = layer(x, key_padding_mask=padding_mask)
        x = self.norm(x)
        s1_logits = self.head(x)
        if use_teacher_forcing:
            sibling_embed = self.embedding.emb_s1(s1_targets)
        else:
            s1_probs = F.softmax(s1_logits.detach(), dim=-1)
            sample_s1_ids = torch.multinomial(
                s1_probs.view(-1, self.s1_vocab_size), 1).view(s1_ids.shape)
            sibling_embed = self.embedding.emb_s1(sample_s1_ids)
        x2 = self.dep_layer(x, sibling_embed, key_padding_mask=padding_mask)
        s2_logits = self.head.cond_forward(x2)
        return s1_logits, s2_logits

    def decode_s1(self, s1_ids, s2_ids, stamp=None, padding_mask=None,
                   past_kv=None):
        """Decode with KV-cache support. Returns (s1_logits, context, new_kv)."""
        x = self.embedding([s1_ids, s2_ids])
        if stamp is not None:
            time_embedding = self.time_emb(stamp)
            x = x + time_embedding
        x = self.token_drop(x)
        new_kv = []
        for i, layer in enumerate(self.transformer):
            pk = past_kv[i] if past_kv is not None else None
            x, kv = layer(x, key_padding_mask=padding_mask, past_kv=pk)
            new_kv.append(kv)
        x = self.norm(x)
        s1_logits = self.head(x)
        return s1_logits, x, new_kv

    def decode_s2(self, context, s1_ids, padding_mask=None):
        sibling_embed = self.embedding.emb_s1(s1_ids)
        x2 = self.dep_layer(context, sibling_embed, key_padding_mask=padding_mask)
        return self.head.cond_forward(x2)


def auto_regressive_inference(tokenizer, model, x, x_stamp, y_stamp,
                               max_context, pred_len, clip=5,
                               T=1.0, top_k=0, top_p=0.99,
                               sample_count=5, verbose=False):
    with torch.inference_mode():
        device = x.device
        x = torch.clip(x, -clip, clip)

        # Expand for sample_count in batch dim
        B = x.size(0)
        x = x.unsqueeze(1).repeat(1, sample_count, 1, 1).reshape(
            -1, x.size(1), x.size(2)).to(device)
        x_stamp = x_stamp.unsqueeze(1).repeat(1, sample_count, 1, 1).reshape(
            -1, x_stamp.size(1), x_stamp.size(2)).to(device)
        y_stamp = y_stamp.unsqueeze(1).repeat(1, sample_count, 1, 1).reshape(
            -1, y_stamp.size(1), y_stamp.size(2)).to(device)

        # Tokenize input
        x_token = tokenizer.encode(x, half=True)

        initial_seq_len = x.size(1)
        total_seq_len = initial_seq_len + pred_len
        full_stamp = torch.cat([x_stamp, y_stamp], dim=1)

        # Sliding window over the context
        context_len = min(initial_seq_len, max_context)
        start_idx = max(0, initial_seq_len - max_context)

        # Initial context tokens
        pre_buf = x_token[0][:, start_idx:start_idx + context_len]
        post_buf = x_token[1][:, start_idx:start_idx + context_len]
        prefill_stamp = full_stamp[:, start_idx:start_idx + context_len, :]

        # Prefill: run context through all layers ONCE, cache KV + hidden states
        # Returns (s1_logits, hidden_states, kv_cache_list)
        s1_logits, hidden_states, past_kv = model.decode_s1(
            pre_buf, post_buf, prefill_stamp
        )

        # Cache hidden states for decode_s2 cross-attention (need all positions)
        # shape: (B, seq_len, d_model)
        cached_hidden = hidden_states

        # --- Autoregressive loop: generate one token at a time ---
        generated_pre = []
        generated_post = []

        ranger = trange if verbose else range
        for i in ranger(pred_len):
            # Position in full sequence
            pos = initial_seq_len + i
            current_stamp = full_stamp[:, pos:pos + 1, :]

            # Latest generated tokens (single token)
            if i == 0:
                latest_pre = pre_buf[:, -1:]
                latest_post = post_buf[:, -1:]
            else:
                latest_pre = generated_pre[-1]
                latest_post = generated_post[-1]

            # Forward through transformer with KV-cache → 1 token output
            s1_logits_step, h_step, new_kv = _decode_step(
                model, latest_pre, latest_post, current_stamp, past_kv
            )
            past_kv = new_kv

            # Append hidden state for decode_s2 cross-attention
            cached_hidden = torch.cat([cached_hidden, h_step], dim=1)

            # Trim cached hidden states to max_context window
            if cached_hidden.size(1) > max_context:
                cached_hidden = cached_hidden[:, -max_context:]

            # Sample s1 token
            sample_pre = sample_from_logits(
                s1_logits_step[:, -1, :],
                temperature=T, top_k=top_k, top_p=top_p, sample_logits=True
            )
            generated_pre.append(sample_pre)

            # Decode s2 using full hidden context + new s1 sample
            s2_logits = model.decode_s2(cached_hidden, sample_pre)
            s2_logits = s2_logits[:, -1, :]
            sample_post = sample_from_logits(
                s2_logits, temperature=T, top_k=top_k, top_p=top_p, sample_logits=True
            )
            generated_post.append(sample_post)

        # Reconstruct full sequences: [context_tokens | generated_tokens]
        all_pre = [x_token[0]] + [g[:, -1:] for g in generated_pre]
        all_post = [x_token[1]] + [g[:, -1:] for g in generated_post]
        full_pre = torch.cat(all_pre, dim=1)
        full_post = torch.cat(all_post, dim=1)

        # Decode predictions from output tokens
        context_start = max(0, total_seq_len - max_context)
        decode_pre = full_pre[:, context_start:total_seq_len].contiguous()
        decode_post = full_post[:, context_start:total_seq_len].contiguous()

        preds = tokenizer.decode([decode_pre, decode_post], half=True)
        preds = preds.reshape(-1, sample_count, preds.size(1), preds.size(2))
        preds = preds.cpu().numpy()
        preds = np.mean(preds, axis=1)

        return preds


def _decode_step(model, s1_ids, s2_ids, stamp, past_kv):
    """Decode a single token step with KV-cache.
    Returns (s1_logits, hidden_states, new_kv)."""
    x = model.embedding([s1_ids, s2_ids])
    if stamp is not None:
        x = x + model.time_emb(stamp)
    x = model.token_drop(x)
    new_kv = []
    for i, layer in enumerate(model.transformer):
        pk = past_kv[i] if past_kv is not None else None
        x, kv = layer.decode(x, key_padding_mask=None, past_kv=pk)
        new_kv.append(kv)
    x = model.norm(x)
    s1_logits = model.head(x)
    return s1_logits, x, new_kv


class KronosPredictor:
     def __init__(self, model, tokenizer, device=None, max_context=512, clip=5):
         self.tokenizer = tokenizer
         self.model = model
         self.max_context = max_context
         self.clip = clip
         self.price_cols = ['open', 'high', 'low', 'close']
         self.vol_col = 'volume'
         self.amt_vol = 'amount'
         self.time_cols = ['minute', 'hour', 'weekday', 'day', 'month']

         if device is None:
             if torch.cuda.is_available():
                 device = "cuda:0"
             elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                 device = "mps"
             else:
                 device = "cpu"

         self.device = device
         self.tokenizer = self.tokenizer.to(self.device)
         self.model = self.model.to(self.device)

     def generate(self, x, x_stamp, y_stamp, pred_len, T, top_k, top_p, sample_count, verbose):
         x_tensor = torch.from_numpy(np.array(x).astype(np.float32)).to(self.device)
         x_stamp_tensor = torch.from_numpy(np.array(x_stamp).astype(np.float32)).to(self.device)
         y_stamp_tensor = torch.from_numpy(np.array(y_stamp).astype(np.float32)).to(self.device)

         preds = auto_regressive_inference(
             self.tokenizer, self.model,
             x_tensor, x_stamp_tensor, y_stamp_tensor,
             self.max_context, pred_len, self.clip,
             T, top_k, top_p, sample_count, verbose,
         )
         preds = preds[:, -pred_len:, :]
         return preds

     def predict(self, df, x_timestamp, y_timestamp, pred_len,
                 T=1.0, top_k=0, top_p=0.9, sample_count=1, verbose=True):
         if not isinstance(df, pd.DataFrame):
             raise ValueError("Input must be a pandas DataFrame.")
         if not all(col in df.columns for col in self.price_cols):
             raise ValueError(f"Price columns {self.price_cols} not found in DataFrame.")

         df = df.copy()
         if self.vol_col not in df.columns:
             df[self.vol_col] = 0.0
             df[self.amt_vol] = 0.0
         if self.amt_vol not in df.columns and self.vol_col in df.columns:
             df[self.amt_vol] = df[self.vol_col] * df[self.price_cols].mean(axis=1)

         if df[self.price_cols + [self.vol_col, self.amt_vol]].isnull().values.any():
             raise ValueError("Input DataFrame contains NaN values.")

         x_time_df = calc_time_stamps(x_timestamp)
         y_time_df = calc_time_stamps(y_timestamp)

         x = df[self.price_cols + [self.vol_col, self.amt_vol]].values.astype(np.float32)
         x_stamp = x_time_df.values.astype(np.float32)
         y_stamp = y_time_df.values.astype(np.float32)

         x_mean, x_std = np.mean(x, axis=0), np.std(x, axis=0)
         x = (x - x_mean) / (x_std + 1e-5)
         x = np.clip(x, -self.clip, self.clip)

         x = x[np.newaxis, :]
         x_stamp = x_stamp[np.newaxis, :]
         y_stamp = y_stamp[np.newaxis, :]

         preds = self.generate(x, x_stamp, y_stamp, pred_len, T, top_k, top_p, sample_count, verbose)

         preds = preds.squeeze(0)
         preds = preds * (x_std + 1e-5) + x_mean

         pred_df = pd.DataFrame(
             preds, columns=self.price_cols + [self.vol_col, self.amt_vol],
             index=y_timestamp,
         )
         return pred_df

    def predict_batch(self, df_list, x_timestamp_list, y_timestamp_list, pred_len,
                      T=1.0, top_k=0, top_p=0.9, sample_count=1, verbose=True):
        if not (isinstance(df_list, (list, tuple)) and
                isinstance(x_timestamp_list, (list, tuple)) and
                isinstance(y_timestamp_list, (list, tuple))):
            raise ValueError("Inputs must be list or tuple types.")
        if not (len(df_list) == len(x_timestamp_list) == len(y_timestamp_list)):
            raise ValueError("All input lists must have consistent lengths.")

        num_series = len(df_list)
        x_list, x_stamp_list, y_stamp_list, means, stds = [], [], [], [], []
        seq_lens, y_lens = [], []

        for i in range(num_series):
            df = df_list[i]
            if not isinstance(df, pd.DataFrame):
                raise ValueError(f"Input at index {i} is not a DataFrame.")
            if not all(col in df.columns for col in self.price_cols):
                raise ValueError(f"DataFrame at index {i} missing price columns.")
            df = df.copy()
            if self.vol_col not in df.columns:
                df[self.vol_col] = 0.0
                df[self.amt_vol] = 0.0
            if self.amt_vol not in df.columns and self.vol_col in df.columns:
                df[self.amt_vol] = df[self.vol_col] * df[self.price_cols].mean(axis=1)
            if df[self.price_cols + [self.vol_col, self.amt_vol]].isnull().values.any():
                raise ValueError(f"DataFrame at index {i} contains NaN values.")

            x_timestamp = x_timestamp_list[i]
            y_timestamp = y_timestamp_list[i]
            x_time_df = calc_time_stamps(x_timestamp)
            y_time_df = calc_time_stamps(y_timestamp)

            x = df[self.price_cols + [self.vol_col, self.amt_vol]].values.astype(np.float32)
            x_stamp = x_time_df.values.astype(np.float32)
            y_stamp = y_time_df.values.astype(np.float32)
            if x.shape[0] != x_stamp.shape[0]:
                raise ValueError(f"Inconsistent lengths at index {i}.")
            if y_stamp.shape[0] != pred_len:
                raise ValueError(f"y_timestamp length at index {i} should equal pred_len.")

            x_mean, x_std = np.mean(x, axis=0), np.std(x, axis=0)
            x_norm = (x - x_mean) / (x_std + 1e-5)
            x_norm = np.clip(x_norm, -self.clip, self.clip)
            x_list.append(x_norm)
            x_stamp_list.append(x_stamp)
            y_stamp_list.append(y_stamp)
            means.append(x_mean)
            stds.append(x_std)
            seq_lens.append(x_norm.shape[0])
            y_lens.append(y_stamp.shape[0])

        if len(set(seq_lens)) != 1:
            raise ValueError(f"Inconsistent historical lengths: {seq_lens}")
        if len(set(y_lens)) != 1:
            raise ValueError(f"Inconsistent prediction lengths: {y_lens}")

        x_batch = np.stack(x_list, axis=0).astype(np.float32)
        x_stamp_batch = np.stack(x_stamp_list, axis=0).astype(np.float32)
        y_stamp_batch = np.stack(y_stamp_list, axis=0).astype(np.float32)

        preds = self.generate(
            x_batch, x_stamp_batch, y_stamp_batch, pred_len,
            T, top_k, top_p, sample_count, verbose,
        )

        pred_dfs = []
        for i in range(num_series):
            preds_i = preds[i] * (stds[i] + 1e-5) + means[i]
            pred_df = pd.DataFrame(
                preds_i, columns=self.price_cols + [self.vol_col, self.amt_vol],
                index=y_timestamp_list[i],
            )
            pred_dfs.append(pred_df)
        return pred_dfs
