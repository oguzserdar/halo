module block_016611 (
    input clk,
    input rst_n,
    input en,
    output reg [3:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 4'd2;
    else if (en) q <= {q[0], q[3:1]} ^ ({4{q[0]}} & 4'b0001);
  end
endmodule
