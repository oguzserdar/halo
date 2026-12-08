module core_20eff5 (
    input [3:0] sel,
    input enable_n,
    output reg [15:0] out
);
  always @* begin
    out = 16'd0;
    if (!enable_n) out[sel] = 1'b1;
  end
endmodule
