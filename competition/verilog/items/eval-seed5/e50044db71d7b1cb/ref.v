module stage_9ecd84 (
    input clk,
    input rst_n,
    input a,
    output q
);
  reg [2:0] st;
  reg [0:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (a) 1'd0: st <= 3'd4; 1'd1: st <= 3'd4; endcase
        3'd1: case (a) 1'd0: st <= 3'd1; 1'd1: st <= 3'd3; endcase
        3'd2: case (a) 1'd0: st <= 3'd4; 1'd1: st <= 3'd2; endcase
        3'd3: case (a) 1'd0: st <= 3'd1; 1'd1: st <= 3'd0; endcase
        3'd4: case (a) 1'd0: st <= 3'd5; 1'd1: st <= 3'd2; endcase
        3'd5: case (a) 1'd0: st <= 3'd3; 1'd1: st <= 3'd0; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 1'd0;
      3'd1: o = 1'd1;
      3'd2: o = 1'd1;
      3'd3: o = 1'd0;
      3'd4: o = 1'd0;
      3'd5: o = 1'd0;
      default: o = 1'd0;
    endcase
  end
  assign q = o;
endmodule
