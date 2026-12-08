module engine_8aa92e (
    input [2:0] sel,
    input enable_n,
    output reg [7:0] out
);
  always @* begin
    out = 8'd0;
    if (!enable_n) out[sel] = 1'b1;
  end
endmodule
